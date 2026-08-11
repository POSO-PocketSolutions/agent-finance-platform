"""Local-only HTTP server for the finance dashboard."""

from __future__ import annotations

import json
import mimetypes
import sqlite3
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .dashboard_compat import get_categories, get_data, get_transactions

_STATIC_DIR = Path(__file__).with_name("static")
_STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


def _truthy(value: str | None) -> bool:
    return (value or "").lower() in {"1", "true", "yes", "on"}


def _handler(database_path: Path) -> type[BaseHTTPRequestHandler]:
    class DashboardHandler(BaseHTTPRequestHandler):
        server_version = "AgentFinanceDashboard/0.1"

        def _headers(self, status: int, content_type: str, length: int) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                "connect-src 'self'; object-src 'none'; base-uri 'none'; "
                "form-action 'none'; frame-ancestors 'none'",
            )
            self.end_headers()

        def _send_bytes(
            self, body: bytes, *, status: int = HTTPStatus.OK, content_type: str
        ) -> None:
            self._headers(status, content_type, len(body))
            self.wfile.write(body)

        def _send_json(self, value: object, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self._send_bytes(body, status=status, content_type="application/json; charset=utf-8")

        def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler contract
            parsed = urlparse(self.path)
            if parsed.path == "/health":
                self._send_json({"status": "ok"})
                return
            params = parse_qs(parsed.query)
            try:
                if parsed.path == "/api/data":
                    self._send_json(
                        get_data(
                            database_path,
                            hide_income=_truthy(params.get("hide_income", [None])[0]),
                        )
                    )
                    return
                if parsed.path == "/api/categories":
                    month = params.get("month", [None])[0]
                    if not month:
                        month = get_data(database_path)["current_month"]
                    self._send_json(get_categories(database_path, month))
                    return
                if parsed.path == "/api/transactions":
                    month = params.get("month", [None])[0]
                    if not month:
                        month = get_data(database_path)["current_month"]
                    category = params.get("category", [None])[0]
                    self._send_json(get_transactions(database_path, month, category))
                    return
                if parsed.path == "/api/services":
                    self._send_json(
                        get_data(
                            database_path,
                            hide_income=_truthy(params.get("hide_income", [None])[0]),
                        )["services_summary"]
                    )
                    return
                if parsed.path == "/api/due_dates":
                    self._send_json(
                        get_data(
                            database_path,
                            hide_income=_truthy(params.get("hide_income", [None])[0]),
                        )["due_dates"]
                    )
                    return
                if parsed.path in {"/api/documents", "/api/receipt_items"}:
                    self._send_json([])
                    return
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            except sqlite3.Error:
                self._send_json(
                    {"ok": False, "error": "database request failed"},
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                )
                return
            static = _STATIC_FILES.get(parsed.path)
            if static:
                filename, content_type = static
                path = _STATIC_DIR / filename
                self._send_bytes(path.read_bytes(), content_type=content_type)
                return
            self._send_json({"ok": False, "error": "not found"}, HTTPStatus.NOT_FOUND)

        def log_message(self, format: str, *args: object) -> None:
            return

    return DashboardHandler


def create_server(
    database_path: str | Path, *, host: str = "127.0.0.1", port: int = 8321
) -> ThreadingHTTPServer:
    """Create a dashboard server bound to localhost by default."""
    return ThreadingHTTPServer((host, port), _handler(Path(database_path)))


def run_server(
    database_path: str | Path, *, host: str = "127.0.0.1", port: int = 8321
) -> None:
    server = create_server(database_path, host=host, port=port)
    print(f"Agent Finance Dashboard: http://{host}:{server.server_address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
