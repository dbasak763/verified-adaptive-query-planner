from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .catalog import Catalog
from .engine import QueryEngine
from .metrics import METRICS

MAX_BODY_BYTES = 1_000_000


def build_server(host: str, port: int, engine: QueryEngine) -> ThreadingHTTPServer:

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/healthz":
                self._send(200, {"status": "ok"})
            elif self.path == "/readyz":
                readiness = engine.readiness()
                readiness["status"] = "ready" if readiness["ready"] else "not_ready"
                self._send(200 if readiness["ready"] else 503, readiness)
            elif self.path == "/capabilities":
                self._send(200, engine.capabilities())
            elif self.path == "/metrics":
                payload = METRICS.prometheus().encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; version=0.0.4")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/query":
                return self._send(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > MAX_BODY_BYTES:
                    raise ValueError(f"request body must be between 1 and {MAX_BODY_BYTES} bytes")
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict) or not isinstance(body.get("question"), str):
                    raise ValueError("body must contain a string 'question'")
                self._send(200, engine.query(body["question"]).to_dict())
            except (ValueError, KeyError, json.JSONDecodeError) as exc:
                self._send(400, {"error": str(exc)})

        def log_message(self, format, *args):
            return

        def _send(self, status: int, body: dict):
            payload = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    return ThreadingHTTPServer((host, port), Handler)


def serve(host: str, port: int, catalog: Catalog, planner=None, direct_client=None) -> None:
    server = build_server(host, port, QueryEngine(catalog, planner=planner, direct_client=direct_client))
    server.serve_forever()
