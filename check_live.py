"""Run the bot's /dataset replies against the live API, and check the search and read routes answer. Spends nothing.

    python check_live.py

/dataset is free and needs no key, so it runs for real here. /search and /read need a key; with none, SpecStream
answers 402 and runs nothing.
"""
import json
import os
import re
import urllib.error
import urllib.request

import research

os.environ.pop("SPECSTREAM_API_KEY", None)
for words in ("federal grants health", "/data/grants"):
    embed = research.dataset(words)
    print(f"/dataset {words}: {embed['title']}")
    first = (embed.get("description") or "").splitlines()[0]
    print("   " + re.sub(r"\[([^\]]*)\]\(([^)]*)\)", r"\1 (\2)", first)[:200])

for path, body in (("/v1/web-search", {"q": "capital of France"}), ("/v1/extract", {"urls": ["https://example.com/"]})):
    request = urllib.request.Request("https://api.specstream.ai" + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": "specstream-discord-bot/1.0"})
    try:
        urllib.request.urlopen(request, timeout=60)
        raise SystemExit(f"expected 402 from {path} without a key")
    except urllib.error.HTTPError as error:
        with error:
            assert error.code == 402 and json.load(error).get("x402Version"), error.code
    print(f"{path}: answers 402 without a key. Set SPECSTREAM_API_KEY to use /search and /read.")
