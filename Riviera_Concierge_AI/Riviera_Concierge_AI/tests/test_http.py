import json
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from http.server import ThreadingHTTPServer

from app.domain import Concierge
from app.server import make_handler


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        api = Concierge(Path(cls.tmp.name) / "http.db", clock=lambda: datetime(2027, 1, 1, 12, tzinfo=timezone.utc))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(api))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls.tmp.cleanup()

    def call(self, path, payload=None, content_type="application/json", raw=None):
        body = json.dumps(payload).encode() if payload is not None else raw
        request = Request(self.base + path, data=body, headers={"Content-Type": content_type})
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            return response.status, json.loads(response.read()), response.headers

    def test_health_endpoint(self):
        status, body, headers = self.call("/health")
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertEqual(headers["Cache-Control"], "no-store")

    def test_malformed_json(self):
        status, body, _ = self.call("/availability", raw=b"{broken")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_json")

    def test_wrong_content_type(self):
        self.assertEqual(self.call("/availability", raw=b"{}", content_type="text/plain")[0], 415)

    def test_oversized_body(self):
        self.assertEqual(self.call("/availability", raw=b" " * 32769)[0], 413)

    def test_unknown_route_is_json(self):
        status, body, _ = self.call("/unknown")
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "not_found")

    def test_full_http_request_lifecycle(self):
        status, search, _ = self.call("/availability", {"session_id": "http-demo", "check_in": "2027-01-22", "check_out": "2027-01-25", "guests": 2})
        self.assertEqual(status, 200)
        body = {"session_id": "http-demo", "quote_id": search["options"][0]["quote_id"], "guest_alias": "DemoGuest", "confirmed": True}
        status, saved, _ = self.call("/requests", body)
        self.assertEqual(status, 201)
        self.assertEqual(self.call("/requests", body)[0], 200)
        self.assertEqual(self.call("/requests/" + saved["request_id"] + "?session_id=http-demo")[0], 200)
        self.assertEqual(self.call("/requests/" + saved["request_id"] + "?session_id=other")[0], 404)


if __name__ == "__main__":
    unittest.main()
