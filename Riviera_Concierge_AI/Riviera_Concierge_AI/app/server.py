"""Dependency-free HTTP transport for a trusted local demonstration.

This server is intentionally not a public production application. Publish
its Docker port only on 127.0.0.1; production needs real identity and a gateway.
"""
from __future__ import annotations

import json
import logging
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .domain import Concierge, DomainError
from .reception_access import ReceptionAccess, key_path

LOG = logging.getLogger("riviera")
MAX_BODY = 32768
STATIC = Path(__file__).with_name("static")
ASSETS = {
    "/reception": ("reception.html", "text/html; charset=utf-8"),
    "/reception/app.js": ("reception.js", "text/javascript; charset=utf-8"),
    "/reception/style.css": ("reception.css", "text/css; charset=utf-8"),
}


def make_handler(service: Concierge, reception: ReceptionAccess | None = None):
    reception = reception or ReceptionAccess.from_file(key_path(service.database))

    class Handler(BaseHTTPRequestHandler):
        server_version = "RivieraDemo/2.0"

        def log_message(self, fmt, *args):
            # Do not log query strings, bodies, aliases or credentials.
            LOG.info("%s %s", self.command, urlsplit(self.path).path)

        def send_json(self, status, value):
            data = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_bytes(status, data, "application/json; charset=utf-8")

        def send_bytes(self, status, data, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; "
                             "style-src 'self'; connect-src 'self'; img-src 'self' data:; "
                             "base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(data)

        def check_host(self):
            hosts = self.headers.get_all("Host") or []
            if len(hosts) != 1:
                raise DomainError("invalid_host", "Use one local Host header.", 400)
            try:
                host = urlsplit("//" + hosts[0])
                port = host.port
                valid = (host.hostname in ("localhost", "127.0.0.1", "::1", "riviera-api")
                         and not host.username and not host.path and not host.query and not host.fragment
                         and (port is None or 1 <= port <= 65535))
            except ValueError:
                valid = False
            if not valid:
                raise DomainError("invalid_host", "Use localhost, 127.0.0.1 or the internal demo service hostname.", 403)

        def authorize_reception(self):
            if self.headers.get("Sec-Fetch-Site") == "cross-site":
                raise DomainError("cross_origin_blocked", "Use the panel on this local origin.", 403)
            origin = self.headers.get("Origin")
            if origin is not None and origin != "http://" + self.headers.get("Host", ""):
                raise DomainError("cross_origin_blocked", "Use the panel on this local origin.", 403)
            reception.authorize(self.headers.get("Authorization"))

        def body(self):
            if self.headers.get("Transfer-Encoding"):
                raise DomainError("unsupported_transfer", "Use a Content-Length JSON request.", 400)
            if self.headers.get_content_type() != "application/json":
                raise DomainError("invalid_content_type", "Use application/json.", 415)
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise DomainError("invalid_length", "Invalid Content-Length.", 400) from exc
            if length < 1 or length > MAX_BODY:
                raise DomainError("invalid_body_size", "JSON body must be 1-32768 bytes.", 413)
            try:
                return json.loads(self.rfile.read(length))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise DomainError("invalid_json", "Malformed JSON.", 400) from exc

        def dispatch(self):
            self.check_host()
            parsed = urlsplit(self.path)
            path = parsed.path.rstrip("/") or "/"
            if path.startswith("/reception/api/"):
                self.authorize_reception()
                if self.command == "GET":
                    if path == "/reception/api/requests":
                        params = parse_qs(parsed.query, keep_blank_values=True)
                        if set(params) - {"status", "limit", "offset"} or any(len(v) != 1 for v in params.values()):
                            raise DomainError("invalid_query", "Use one status, limit and offset.")
                        try:
                            limit = int(params.get("limit", ["50"])[0])
                            offset = int(params.get("offset", ["0"])[0])
                        except ValueError as exc:
                            raise DomainError("invalid_pagination", "Use integer pagination values.") from exc
                        return 200, service.list_requests(params.get("status", ["all"])[0], limit, offset)
                    if path.startswith("/reception/api/requests/"):
                        return 200, service.get_staff_request(path.removeprefix("/reception/api/requests/"))
                elif self.command == "POST":
                    if path == "/reception/api/demo-request":
                        if self.body() != {}:
                            raise DomainError("invalid_fields", "Send an empty JSON object for a synthetic demo.")
                        return 201, service.create_panel_demo()
                    if path.startswith("/reception/api/requests/") and path.endswith("/decision"):
                        rid = path.removeprefix("/reception/api/requests/").removesuffix("/decision")
                        return 200, service.review_request(rid, self.body(), actor=reception.actor)
                raise DomainError("not_found", "Unknown receptionist route or method.", 404)
            if self.command == "GET":
                if path in ASSETS:
                    name, mime = ASSETS[path]
                    return 200, (STATIC / name).read_bytes(), mime
                if path in ("/", "/health"):
                    return 200, service.health()
                if path == "/hotel":
                    return 200, service.hotel_info()
                if path == "/demo-examples":
                    return 200, service.demo_examples()
                if path.startswith("/requests/"):
                    params = parse_qs(parsed.query)
                    if set(params) != {"session_id"} or len(params["session_id"]) != 1:
                        raise DomainError("invalid_session", "Supply one session_id query parameter.")
                    return 200, service.get_request(path.removeprefix("/requests/"), params["session_id"][0])
            elif self.command == "POST":
                if path == "/availability":
                    return 200, service.availability(self.body())
                if path == "/requests":
                    result = service.create_request(self.body())
                    return (200 if result["replayed"] else 201), result
            raise DomainError("not_found", "Unknown route or HTTP method.", 404)

        def handle_request(self):
            self.connection.settimeout(15)
            try:
                result = self.dispatch()
                if len(result) == 3:
                    self.send_bytes(*result)
                    return
                status, response = result
            except DomainError as exc:
                status, response = exc.status, {"demo": True, "error": {"code": exc.code, "message": exc.message}}
            except sqlite3.OperationalError:
                status, response = 503, {"error": {"code": "database_unavailable", "message": "Retry shortly."}}
            except (TimeoutError, ConnectionError):
                return
            except Exception:
                LOG.exception("Unexpected error on %s", urlsplit(self.path).path)
                status, response = 500, {"error": {"code": "internal_error", "message": "Inspect local service logs."}}
            self.send_json(status, response)

        do_GET = handle_request
        do_POST = handle_request
        do_OPTIONS = handle_request

    return Handler


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    service = Concierge(os.environ.get("DATABASE_PATH", str(Path("runtime") / "riviera.db")))
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8088"))
    server = ThreadingHTTPServer((host, port), make_handler(service))
    LOG.info("Local demo API listening on %s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
