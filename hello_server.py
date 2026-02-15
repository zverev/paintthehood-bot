from __future__ import annotations

import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class HelloHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        body = b"Hello from hello-server\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


if __name__ == "__main__":
    host = os.getenv("HELLO_HOST", "0.0.0.0")
    port = int(os.getenv("HELLO_PORT", "8080"))
    server = ThreadingHTTPServer((host, port), HelloHandler)
    print(f"hello-server listening on {host}:{port}")
    server.serve_forever()
