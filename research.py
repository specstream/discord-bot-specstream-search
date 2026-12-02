"""What the bot posts, as Discord embed dicts, with no Discord call in it, so it is tested offline.

    /search <question>            a cited answer and the top sources
    /read <url> [question]        the page's main text, or only the passages that answer the question
    /dataset <words or /data/..>  ready lists that match, or a list's size and its newest rows with sources

Web text is escaped for Discord Markdown, only http and https addresses become links, and every embed stays
under Discord's limits. The bot also posts with mentions turned off, so no page can ping anyone.
"""
from __future__ import annotations

import re
from urllib.parse import quote, urlsplit

import specstream_client as ss

TITLE_LIMIT, DESCRIPTION_LIMIT, FIELD_NAME_LIMIT, FIELD_VALUE_LIMIT, FIELDS_LIMIT, EMBED_LIMIT = 256, 4096, 256, 1024, 25, 6000
SOURCES_SHOWN = 5
ROWS_SHOWN = 5
COLOR = 0x1B1B1B
MARKDOWN = re.compile(r"([\\*_~`|\[\]()])")
LINE_START = re.compile(r"^(\s*)([>#-])", re.MULTILINE)  # a quote, heading or list only at a line's start


def escape(text: object) -> str:
    """Discord Markdown escaping, so web text shows as written and cannot draw links, spoilers or headings."""
    return LINE_START.sub(r"\1\\\2", MARKDOWN.sub(r"\\\1", str(text or "")))


def cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip("\\ ") + "…"


def is_web(url: object) -> bool:
    return urlsplit(str(url or "")).scheme in ("http", "https")


def link(url: object, label: object) -> str:
    """A masked link for an http or https address; the label alone, escaped, for anything else."""
    shown = cut(escape(label or url), 200)
    if not is_web(url):
        return shown
    return f"[{shown}]({quote(str(url), safe=':/?#@!$&*+,;=%~.-_')})"


def embed(title: str, description: str = "", fields: list[tuple[str, str]] = (), url: str = "", footer: str = "") -> dict:
    out: dict = {"type": "rich", "color": COLOR, "title": cut(title, TITLE_LIMIT)}
    if is_web(url):
        out["url"] = url
    if description:
        out["description"] = cut(description, DESCRIPTION_LIMIT)
    if footer:
        out["footer"] = {"text": cut(footer, 2048)}
    used = len(out["title"]) + len(out.get("description", "")) + len(footer)
    out["fields"] = []
    for name, value in list(fields)[:FIELDS_LIMIT]:
        name, value = cut(name or "​", FIELD_NAME_LIMIT), cut(value or "​", FIELD_VALUE_LIMIT)
        if used + len(name) + len(value) > EMBED_LIMIT:
            break
        used += len(name) + len(value)
        out["fields"].append({"name": name, "value": value, "inline": False})
    return out


def problem(error: ss.SpecStreamError) -> dict:
    if error.status == 402:
        text = "The SpecStream balance is too low for this. Add credit at https://specstream.ai/workspace"
    elif error.status == 429:
        text = "Too many requests at once. Try again in a minute."
    else:
        text = error.message
    return embed("Could not answer", escape(text))


def search(question: str) -> dict:
    question = question.strip()[:2000]
    try:
        data = ss.web_search(question)
    except ss.SpecStreamError as error:
        return problem(error)
    answer = data.get("answer") or {}
    sources = [s for s in data.get("sources") or [] if s.get("url")]
    if answer.get("value"):
        description = f"**{escape(answer['value'])}**\n{link(answer.get('page'), 'Source')}"
    elif sources:
        description = "The sources below are the best matches on the web today."
    else:
        description = "No page on the web answers this yet. Try other words."
    fields = []
    for s in sources[:SOURCES_SHOWN]:
        when = f" · {escape(str(s['published'])[:10])}" if s.get("published") else ""
        value = f"{link(s['url'], s.get('site') or s['url'])}{when}\n{escape(cut(s.get('snippet') or '', 300))}"
        fields.append((escape(s.get("title") or s.get("site") or s["url"]), value))
    took = f" in {data['took_ms']:,} ms" if isinstance(data.get("took_ms"), int) else ""
    return embed(escape(question), description, fields, footer=f"Live web search by SpecStream{took}")


def read(url: str, question: str = "") -> dict:
    url = url.strip()
    if not is_web(url):
        return embed("Send a full http or https address.")
    try:
        page = ss.extract(url, question.strip()[:2000])
    except ss.SpecStreamError as error:
        return problem(error)
    status = page.get("status") or "failed"
    if status != "ok":
        return embed("Could not read this page", f"{link(url, url)}: {escape(status)}")
    details = [x for x in (page.get("published") and f"published {str(page['published'])[:10]}",
                           page.get("read_from") and f"read from {page['read_from']}") if x]
    text = (page.get("text") or "").strip() or "No main text on this page."
    return embed(escape(page.get("title") or url), escape(cut(text, 3500)), url=url,
                 footer=" · ".join(details) or "Read by SpecStream")


def dataset(words: str) -> dict:
    words = words.strip()
    try:
        if words.startswith("/data/"):
            info, sample = ss.describe(words), ss.sample(words)
            hidden = set(sample.get("hidden_columns") or [])
            columns = [c for c in info.get("columns") or [] if c not in hidden and c != "Source"][:4]
            fields = []
            for row in (sample.get("rows") or [])[:ROWS_SHOWN]:
                cells = [escape(row.get(c)) for c in columns if row.get(c) not in (None, "")]
                source = row.get("Source")
                fields.append((cut(cells[0] if cells else "Row", 200), " · ".join(cells[1:]) + (f"\n{link(source, 'Source')}" if is_web(source) else "")))
            description = f"{info.get('rows') or 0:,} rows · {escape(info.get('period'))}"
            return embed(escape(info.get("title") or words), description, fields, url="https://specstream.ai" + words,
                         footer="Free sample of the newest rows. The whole list as CSV is on its page.")
        found = ss.find_lists(words)
    except ss.SpecStreamError as error:
        return problem(error)
    if not found:
        return embed(f"No ready list matches {escape(words)}")
    lines = [f"`{item.get('rows') or 0:>9,}` {link('https://specstream.ai' + item['page'], item.get('title') or item['page'])}"
             for item in found if item.get("page")]
    return embed(f"Ready lists for {escape(words)}", "\n".join(lines), footer="Open one with /dataset /data/...")
