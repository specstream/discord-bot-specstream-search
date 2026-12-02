import asyncio
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import fake_api  # noqa: E402

API_SERVER, API_URL = fake_api.start(fake_api.SpecStreamAPI)
import specstream_client  # noqa: E402

specstream_client.API = API_URL
import research  # noqa: E402

try:
    import bot
    import discord
except ImportError:  # discord.py not installed: the embed tests still run
    bot = None


def everything(embed: dict) -> str:
    parts = [embed.get("title", ""), embed.get("description", ""), (embed.get("footer") or {}).get("text", "")]
    for field in embed.get("fields", []):
        parts += [field["name"], field["value"]]
    return "\n".join(parts)


def within_limits(test: unittest.TestCase, embed: dict) -> None:
    test.assertLessEqual(len(embed["title"]), research.TITLE_LIMIT)
    test.assertLessEqual(len(embed.get("description", "")), research.DESCRIPTION_LIMIT)
    test.assertLessEqual(len(embed["fields"]), research.FIELDS_LIMIT)
    for field in embed["fields"]:
        test.assertTrue(field["name"] and field["value"])
        test.assertLessEqual(len(field["name"]), research.FIELD_NAME_LIMIT)
        test.assertLessEqual(len(field["value"]), research.FIELD_VALUE_LIMIT)
    total = len(embed["title"]) + len(embed.get("description", "")) + len((embed.get("footer") or {}).get("text", ""))
    total += sum(len(f["name"]) + len(f["value"]) for f in embed["fields"])
    test.assertLessEqual(total, research.EMBED_LIMIT)


class EmbedTest(unittest.TestCase):
    def setUp(self):
        os.environ["SPECSTREAM_API_KEY"] = "test-key"
        fake_api.SpecStreamAPI.seen.clear()

    def test_search_answer_with_source_on_the_fast_tier(self):
        shown = research.search("When do the AI Act GPAI rules apply?")
        self.assertEqual(fake_api.SpecStreamAPI.seen[-1]["body"], {"q": "When do the AI Act GPAI rules apply?", "speed": "fast"})
        self.assertIn("**August 2, 2025**\n[Source](https://eu.example/ai-act)", shown["description"])
        self.assertEqual(shown["fields"][0]["name"], "AI Act \\| timeline")
        within_limits(self, shown)

    def test_web_text_cannot_draw_links_or_spoilers(self):
        text = everything(research.search("anything"))
        self.assertNotIn("[click here](https://evil.example)", text)
        self.assertIn("\\[click here\\]\\(https://evil.example\\)", text)
        self.assertNotIn("||spoiler||", text)
        self.assertNotIn("](javascript:", text)

    def test_escape_keeps_dates_and_quotes_only_line_starts(self):
        self.assertEqual(research.escape("2026-11-03 > 5"), "2026-11-03 > 5")
        self.assertEqual(research.escape("> quote\n# head\n- item"), "\\> quote\n\\# head\n\\- item")
        self.assertEqual(research.escape("**a** _b_ `c` ||d||"), "\\*\\*a\\*\\* \\_b\\_ \\`c\\` \\|\\|d\\|\\|")

    def test_no_result(self):
        self.assertIn("No page on the web answers this yet", research.search("nothing at all")["description"])

    def test_read_whole_page_and_passages_and_bad_address(self):
        page = research.read("https://example.com/report")
        self.assertEqual(fake_api.SpecStreamAPI.seen[-1]["body"], {"urls": ["https://example.com/report"], "format": "markdown"})
        self.assertEqual(page["url"], "https://example.com/report")
        self.assertIn("Report <2026>", page["title"])
        within_limits(self, page)
        passages = research.read("https://example.com/report", "How much did revenue rise?")
        self.assertEqual(fake_api.SpecStreamAPI.seen[-1]["body"]["query"], "How much did revenue rise?")
        self.assertEqual(passages["description"], "Revenue rose 12%.")
        self.assertIn("published 2026-11-03", passages["footer"]["text"])
        self.assertIn("not\\_found", research.read("https://gone.example/")["description"])
        calls = len(fake_api.SpecStreamAPI.seen)
        self.assertEqual(research.read("file:///etc/passwd")["title"], "Send a full http or https address.")
        self.assertEqual(len(fake_api.SpecStreamAPI.seen), calls)

    def test_dataset_sample_with_nulls_and_hidden_columns(self):
        os.environ["SPECSTREAM_API_KEY"] = ""
        shown = research.dataset("/data/grants")
        text = everything(shown)
        self.assertIn("1,097 rows", text)
        self.assertNotIn("Contact email", text)
        self.assertIn("[Source](https://www.grants.gov/search-results-detail/1)", text)
        self.assertEqual(shown["url"], "https://specstream.ai/data/grants")
        within_limits(self, shown)
        self.assertTrue(all(s.get("auth") is None for s in fake_api.SpecStreamAPI.seen))

    def test_dataset_search(self):
        self.assertIn("675", research.dataset("federal grants health")["description"])
        self.assertIn("No ready list matches", research.dataset("zzz")["title"])

    def test_errors_read_plainly(self):
        os.environ["SPECSTREAM_API_KEY"] = "low-balance"
        self.assertIn("balance is too low", research.search("q")["description"])
        os.environ["SPECSTREAM_API_KEY"] = "busy"
        self.assertIn("Try again in a minute", research.read("https://example.com/")["description"])
        os.environ["SPECSTREAM_API_KEY"] = ""
        self.assertIn("SPECSTREAM\\_API\\_KEY", research.search("q")["description"])


class FakeResponse:
    def __init__(self, log):
        self.log = log

    async def defer(self, thinking=False):
        self.log.append(("defer", thinking))


class FakeFollowup:
    def __init__(self, log):
        self.log = log

    async def send(self, embed=None, allowed_mentions=None):
        self.log.append(("send", embed, allowed_mentions))


class FakeInteraction:
    def __init__(self):
        self.log = []
        self.response = FakeResponse(self.log)
        self.followup = FakeFollowup(self.log)


@unittest.skipIf(bot is None, "pip install -r requirements.txt to test the discord.py wiring")
class CommandTest(unittest.TestCase):
    def setUp(self):
        os.environ["SPECSTREAM_API_KEY"] = "test-key"

    def run_command(self, command, *args):
        interaction = FakeInteraction()
        asyncio.run(command.callback(interaction, *args))
        return interaction.log

    def test_defers_first_then_sends_with_no_mentions(self):
        log = self.run_command(bot.search_command, "When do the AI Act GPAI rules apply?")
        self.assertEqual(log[0], ("defer", True))
        _, embed, mentions = log[1]
        self.assertIsInstance(embed, discord.Embed)
        self.assertEqual(embed.title, "When do the AI Act GPAI rules apply?")
        self.assertFalse(mentions.everyone or mentions.users or mentions.roles)

    def test_read_and_dataset_commands(self):
        self.assertEqual(self.run_command(bot.read_command, "https://example.com/report", "")[1][1].url, "https://example.com/report")
        self.assertIn("1,097 rows", self.run_command(bot.dataset_command, "/data/grants")[1][1].description)

    def test_commands_are_registered_with_their_options(self):
        names = {c.name: [p.name for p in c.parameters] for c in (bot.search_command, bot.read_command, bot.dataset_command)}
        self.assertEqual(names, {"search": ["question"], "read": ["url", "question"], "dataset": ["words"]})


if __name__ == "__main__":
    unittest.main()
