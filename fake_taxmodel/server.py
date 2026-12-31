"""Fake tax-model over real HTTP, for manual runs.

    python -m fake_taxmodel.server [--profile normal] [--port 8081]

Uses real time: a stall really takes 40 s.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from fake_taxmodel.clock import RealClock
from fake_taxmodel.engine import FakeTaxModel
from fake_taxmodel.roll import PROFILES



class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: "FakeServer"

    def do_GET(self) -> None:
        self._handle()

    def do_POST(self) -> None:
        self._handle()

    def _handle(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        engine = self.server.engine
        ticket = engine.begin(self.command, self.path, dict(self.headers.items()), body)
        if ticket.delay > 0:
            engine.clock.sleep(ticket.delay)
        reply = engine.finish(ticket)
        try:
            self.send_response(reply.status)
            for k, v in reply.headers:
                self.send_header(k, v)
            self.end_headers()
            if reply.drop:
                self.wfile.write(reply.body[: len(reply.body) // 2])
                self.wfile.flush()
                self.connection.shutdown(socket.SHUT_RDWR)
                self.close_connection = True
            else:
                self.wfile.write(reply.body)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True  # client gave up (e.g. timed out on a stall)

    def log_message(self, fmt, *args) -> None:
        if self.server.verbose:
            super().log_message("%s %s", self.command, self.path.split("?")[0])


class FakeServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, engine: FakeTaxModel, host: str = "127.0.0.1", port: int = 0, verbose: bool = False):
        super().__init__((host, port), _Handler)
        self.engine = engine
        self.verbose = verbose

    @property
    def base_url(self) -> str:
        host, port = self.server_address[:2]
        return f"http://{host}:{port}"


def serve_in_thread(engine: FakeTaxModel, host: str = "127.0.0.1", port: int = 0) -> FakeServer:
    server = FakeServer(engine, host, port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the fake tax-model over HTTP.")
    parser.add_argument("--profile", default="normal", choices=sorted(PROFILES))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8081)
    parser.add_argument("--script", type=Path, help="JSON list of outcomes to play before random failures")
    parser.add_argument("--verbose", action="store_true", help="log every request")
    args = parser.parse_args()

    key = os.environ.get("TAXMODEL_API_KEY")
    if not key:
        parser.error("Set TAXMODEL_API_KEY before starting the local server.")

    engine = FakeTaxModel.with_defaults(clock=RealClock())
    engine.register_key(key, profile=args.profile)
    if args.script:
        engine.set_script(key, json.loads(args.script.read_text()))

    server = FakeServer(engine, args.host, args.port, verbose=args.verbose)
    print(f"fake tax-model on {server.base_url}  (profile {args.profile})", flush=True)
    print(f"  POST {server.base_url}/v1/chat/completions")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
