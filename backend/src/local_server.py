"""Run the Lambda handler locally on http://localhost:8787 (stdlib only, no SAM/Docker needed).

  python src/local_server.py
Env vars from config.py apply, e.g. LLM_PROVIDER=bedrock LISTINGS_SOURCE=dynamodb python src/local_server.py
"""
from __future__ import annotations

import os
from http.server import BaseHTTPRequestHandler, HTTPServer

from handler import lambda_handler

PORT = int(os.environ.get("PORT", "8787"))


class Handler(BaseHTTPRequestHandler):
    def _dispatch(self, method: str) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8") if length else None
        event = {"rawPath": self.path.split("?")[0], "body": body,
                 "requestContext": {"http": {"method": method}}}
        resp = lambda_handler(event)
        self.send_response(resp["statusCode"])
        for k, v in resp["headers"].items():
            self.send_header(k, v)
        self.end_headers()
        if resp["body"]:
            self.wfile.write(resp["body"].encode("utf-8"))

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_OPTIONS(self):
        self._dispatch("OPTIONS")


if __name__ == "__main__":
    print(f"backend on http://localhost:{PORT}  (POST /search, GET /health)")
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
