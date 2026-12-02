# Discord bot for live web search with sources

A Discord bot, built on discord.py, that brings [SpecStream](https://specstream.ai/search-api?src=gh-discord-bot), the live web data engine, into any server with three slash commands. `/search` answers from the web as it is today, with the page each answer came from. `/read` turns any page or PDF into clean text, or only the passages that answer your question. `/dataset` finds and opens ready datasets, each row with its official source.

```
/search question: When do the EU AI Act rules for general purpose models apply?
/read url: https://example.com/annual-report.pdf question: How much did revenue grow?
/dataset words: federal grants health
/dataset words: /data/grants
```

SpecStream is first on WideSearch and 99 on SimpleQA Verified ([benchmarks](https://specstream.ai/benchmarks)). `/search` runs on the fast tier, which answers at a 937 ms median over 6,548 live calls in the 7 days to December 1, 2026.

## Set up

1. In the [Discord Developer Portal](https://discord.com/developers/applications), create an application, open Bot and reset the token.
2. Under OAuth2, URL Generator, choose the `bot` and `applications.commands` scopes and the Send Messages and Embed Links permissions, then open the link to add the bot to your server. It needs no privileged intents.
3. Get a SpecStream key under Agents & API at [specstream.ai/workspace](https://specstream.ai/workspace). New accounts get $2 of free credit, which is 2,000 fast searches, with no card.

```bash
git clone https://github.com/specstream/discord-bot-specstream-search
cd discord-bot-specstream-search
pip install -r requirements.txt
cp .env.example .env              # fill it in, then load it into your shell
python bot.py
```

Set `DISCORD_GUILD_ID` to a test server's ID and the commands show there at once; without it they sync to every server, which Discord can take up to an hour to show.

## How it answers

| File | What it does |
|---|---|
| [`bot.py`](bot.py) | The three commands. Each defers at once, as Discord asks within 3 seconds, runs the SpecStream call off the event loop, then sends one embed with mentions turned off. |
| [`research.py`](research.py) | The embeds, with no Discord call in it. Web text is escaped for Discord Markdown, so a page cannot draw links, spoilers or headings; only `http` and `https` addresses become links; every embed stays under Discord's limits (title 256, description 4,096, 25 fields of 1,024, 6,000 in all). |
| [`specstream_client.py`](specstream_client.py) | SpecStream calls with the standard library: `web_search`, `extract` (with an optional question), and the free `describe`, `sample` and `find_lists`. |

A low balance, a rate limit or a missing key each get a plain sentence in the embed, never a stack trace.

## Prices

| | Price |
|---|---|
| `/search`: fast web search | $1 per 1,000 |
| `/read`: Extract API | $0.80 per 1,000 pages |
| `/dataset`: dataset search and free sample | free |
| Free credit on sign up | $2, which is 2,000 fast searches, no card |
| [Monthly Pro Pass](https://specstream.ai/v1/billing/credit-plans/checkout?plan=starter) | $49 a month: 5,000 ready list rows a month and $49 of API credit |

## Test

```bash
python -m unittest discover -s tests -v
python check_live.py
```

The unit tests run offline against a local stand-in for SpecStream. They call each command's own callback with a stand-in interaction to check that it defers first and posts with no mentions, and they cover null titles and snippets, a title that tries `@everyone`, a forged link and a spoiler, a `javascript:` address, a 5,000 character snippet, a page that is gone, and 402 and 429 replies. `check_live.py` runs `/dataset` against the live API and checks that search and read answer 402 without a key, so it spends nothing:

```
/dataset federal grants health: Ready lists for federal grants health
   `      714` Federal grants from the Department of Health and Human Services (https://specstream.ai/data/grants/department/department-of-health-and-human-services)
/dataset /data/grants: Open federal grant opportunities
   1,097 rows · open and forecast opportunities on Grants.gov on the build day
/v1/web-search: answers 402 without a key. Set SPECSTREAM_API_KEY to use /search and /read.
/v1/extract: answers 402 without a key. Set SPECSTREAM_API_KEY to use /search and /read.
```

## Links

* Search API: [specstream.ai/search-api](https://specstream.ai/search-api)
* Extract API: [specstream.ai/extract-api](https://specstream.ai/extract-api)
* Every dataset: [specstream.ai/data](https://specstream.ai/data)
* Prices: [specstream.ai/pricing](https://specstream.ai/pricing)

## License

MIT
