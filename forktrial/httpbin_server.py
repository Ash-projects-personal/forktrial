"""Local httpbin server for the probe runner.

The old `requests` test suite (2020-2022 era) does not use the
pytest-httpbin fixture: it builds URLs from the `HTTPBIN_URL` environment
variable, defaulting to the public http://httpbin.org/. The official
SWE-bench harness points that variable at a local httpbin server. This
module does the same: a threaded WSGI server running the `httpbin` Flask
app on 127.0.0.1, so probe runs are fast, offline, and deterministic.
"""

from __future__ import annotations

import os
import threading
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server


class ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class LocalHttpbin:
    """Context manager: start a local httpbin, expose its URL, stop it."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0):
        self.host = host
        self.port = port
        self._server = None
        self._thread = None

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def __enter__(self) -> "LocalHttpbin":
        from httpbin import app as httpbin_app

        self._server = make_server(
            self.host, self.port, httpbin_app,
            server_class=ThreadingWSGIServer,
        )
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(
            target=self._server.serve_forever, daemon=True)
        self._thread.start()
        os.environ["FORKTRIAL_HTTPBIN_URL"] = self.url
        return self

    def __exit__(self, *exc) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        os.environ.pop("FORKTRIAL_HTTPBIN_URL", None)
