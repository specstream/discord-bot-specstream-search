"""A local stand-in for api.specstream.ai, so the tests run offline and spend nothing.

The SpecStream stand-in answers the real shapes with the awkward cases: null titles and snippets, a title that
tries to ping a channel and forge a link, a javascript: address, a 5,000 character snippet and a page that is gone."""
from __future__ import annotations

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOSTILE = "@everyone **Win** [click here](https://evil.example) ||spoiler||"
SEARCH = {"data": {
    "kind": "fact", "took_ms": 912, "price_usd": 0.001,
    "answer": {"value": "August 2, 2025", "page": "https://eu.example/ai-act"},
    "sources": [
        {"url": "https://eu.example/ai-act", "title": "AI Act | timeline", "site": "eu.example", "snippet": "GPAI rules apply",
         "published": "2025-07-30", "cited": True},
        {"url": "https://spam.example/x", "title": HOSTILE, "site": None, "snippet": "x" * 5000},
        {"url": "javascript:alert(1)", "title": None, "site": "", "snippet": None},
    ]}}


class SpecStreamAPI(BaseHTTPRequestHandler):
    seen: list[dict] = []

    def log_message(self, *args):
        pass

    def _send(self, status: int, body: dict) -> None:
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        auth = self.headers.get("Authorization") or ""
        SpecStreamAPI.seen.append({"path": self.path, "body": body, "auth": auth})
        if auth == "Bearer low-balance":
            return self._send(402, {"error": {"code": "payment_required", "message": "Add credit.", "details": {}}})
        if auth == "Bearer busy":
            return self._send(429, {"error": {"code": "rate_limited", "message": "Slow down.", "details": {}}})
        if self.path == "/v1/web-search":
            if body.get("q") == "nothing at all":
                return self._send(200, {"data": {"answer": None, "sources": [], "rows": []}})
            return self._send(200, SEARCH)
        if self.path == "/v1/extract":
            url = body["urls"][0]
            if "gone" in url:
                return self._send(200, {"data": {"results": [{"url": url, "status": "not_found", "title": None, "text": None}]}})
            if body.get("query"):
                return self._send(200, {"data": {"results": [{"url": url, "status": "ok", "title": "Report", "text": "Revenue rose 12%.",
                                                              "published": "2026-11-03", "read_from": "live"}]}})
            return self._send(200, {"data": {"results": [{"url": url, "status": "ok", "title": "Report <2026>",
                                                          "text": "# Revenue\n" + "a & b " * 2000, "read_from": "live"}]}})
        self._send(404, {"error": {"code": "not_found", "message": "Not found"}})

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        SpecStreamAPI.seen.append({"path": url.path, "query": q, "auth": self.headers.get("Authorization")})
        if url.path == "/v1/data/lists":
            return self._send(200, {"page": q["page"], "title": "Open federal grant opportunities", "rows": 1097,
                                    "columns": ["Title", "Agency", "Contact email", "Closes", "Source"],
                                    "period": "open and forecast opportunities on Grants.gov on the build day"})
        if url.path == "/v1/data/lists/sample":
            return self._send(200, {"page": q["page"], "hidden_columns": ["Contact email"], "rows": [
                {"_id": "a", "Title": "Rural <health>", "Agency": None, "Contact email": "", "Closes": "2027-01-15",
                 "Source": "https://www.grants.gov/search-results-detail/1"},
                {"_id": "b", "Title": "", "Agency": "NIH", "Closes": None, "Source": None},
            ]})
        if url.path == "/v1/data/lists/search":
            if q.get("q") == "zzz":
                return self._send(200, {"lists": []})
            return self._send(200, {"lists": [{"page": "/data/grants/category/health", "title": "Federal grants for Health", "rows": 675},
                                              {"page": "/data/grants", "title": None, "rows": None}]})
        self._send(404, {"error": {"code": "not_found", "message": "Not found"}})


def start(handler) -> tuple[ThreadingHTTPServer, str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"
