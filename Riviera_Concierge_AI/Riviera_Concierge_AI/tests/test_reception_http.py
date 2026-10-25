import json
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from app.domain import Concierge
from app.reception_access import ReceptionAccess
from app.server import make_handler


class ReceptionHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token = "H" * 43  # Deliberate test-only capability, never a shipped runtime key.
        cls.api = Concierge(Path(cls.tmp.name) / "http.db",
                            clock=lambda: datetime(2027, 1, 1, 12, tzinfo=timezone.utc))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                         make_handler(cls.api, ReceptionAccess(cls.token)))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls.tmp.cleanup()

    def call(self, path, body=None, *, staff=False, headers=None, method=None):
        headers = {"Content-Type": "application/json", **(headers or {})}
        if staff:
            headers["Authorization"] = "Bearer " + self.token
        request = Request(self.base + path, data=None if body is None else json.dumps(body).encode(),
                          headers=headers, method=method)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            data = response.read()
            result = json.loads(data) if response.headers.get_content_type() == "application/json" else data.decode()
            return response.status, result, response.headers

    def create(self):
        sid = "http-review-" + uuid4().hex
        _, result, _ = self.call("/availability", {"session_id": sid, "check_in": "2027-01-22",
                                                  "check_out": "2027-01-25", "guests": 2})
        _, saved, _ = self.call("/requests", {"session_id": sid, "quote_id": result["options"][0]["quote_id"],
                                             "guest_alias": "DemoGuest", "confirmed": True})
        return saved, sid

    def decision(self, item, **changes):
        return {"decision": "approve", "expected_version": item["version"], "reason": "Private staff note.", **changes}

    def test_assets_are_public_but_contain_no_access_key(self):
        for path, mime in (("/reception", "text/html"), ("/reception/app.js", "text/javascript"),
                           ("/reception/style.css", "text/css")):
            status, content, headers = self.call(path)
            self.assertEqual(status, 200)
            self.assertEqual(headers.get_content_type(), mime)
            self.assertNotIn(self.token, content)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
            self.assertIsNone(headers.get("Access-Control-Allow-Origin"))

    def test_all_staff_data_and_writes_require_key(self):
        item, _ = self.create()
        for path, body in (("/reception/api/requests", None),
                           ("/reception/api/requests/" + item["request_id"], None),
                           ("/reception/api/requests/" + item["request_id"] + "/decision", self.decision(item)),
                           ("/reception/api/demo-request", {})):
            status, result, _ = self.call(path, body)
            self.assertEqual(status, 401)
            self.assertEqual(result["error"]["code"], "reception_unauthorized")
        self.assertEqual(self.api.get_staff_request(item["request_id"])["status"], "pending_review_demo")

    def test_wrong_key_rejected(self):
        self.assertEqual(self.call("/reception/api/requests", headers={"Authorization": "Bearer wrong"})[0], 401)

    def test_approved_status_is_visible_to_same_chat_but_staff_note_is_private(self):
        item, sid = self.create()
        path = "/reception/api/requests/" + item["request_id"] + "/decision"
        status, decision, _ = self.call(path, self.decision(item), staff=True, headers={"Origin": self.base})
        self.assertEqual(status, 200)
        self.assertEqual(decision["status"], "approved_demo")
        status, guest, _ = self.call("/requests/" + item["request_id"] + "?session_id=" + sid)
        self.assertEqual(status, 200)
        self.assertEqual(guest["status"], "approved_demo")
        self.assertNotIn("Private staff note", json.dumps(guest))
        self.assertEqual(self.call("/requests/" + item["request_id"] + "?session_id=other")[0], 404)

    def test_staff_endpoint_does_not_trust_body_actor(self):
        item, _ = self.create()
        path = "/reception/api/requests/" + item["request_id"] + "/decision"
        self.assertEqual(self.call(path, self.decision(item, actor="manager"), staff=True)[0], 422)

    def test_guest_creation_cannot_inject_approved_status(self):
        _, result, _ = self.call("/availability", {"session_id": "injection", "check_in": "2027-01-22",
                                                  "check_out": "2027-01-25", "guests": 2})
        status, _, _ = self.call("/requests", {"session_id": "injection", "quote_id": result["options"][0]["quote_id"],
                                               "guest_alias": "Demo", "confirmed": True, "status": "approved_demo"})
        self.assertEqual(status, 422)

    def test_cross_origin_request_rejected_even_with_valid_key(self):
        item, _ = self.create()
        path = "/reception/api/requests/" + item["request_id"] + "/decision"
        for headers in ({"Origin": "http://untrusted.example"}, {"Origin": "null"},
                        {"Sec-Fetch-Site": "cross-site"}):
            status, result, _ = self.call(path, self.decision(item), staff=True, headers=headers)
            self.assertEqual(status, 403)
            self.assertEqual(result["error"]["code"], "cross_origin_blocked")
        self.assertEqual(self.api.get_staff_request(item["request_id"])["status"], "pending_review_demo")

    def test_untrusted_host_blocked(self):
        self.assertEqual(self.call("/reception/api/requests", staff=True, headers={"Host": "untrusted.example"})[0], 403)

    def test_no_cors_preflight_permission(self):
        status, _, headers = self.call("/reception/api/requests", method="OPTIONS",
                                        headers={"Origin": "http://untrusted.example"})
        self.assertEqual(status, 403)
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))

    def test_list_filter_and_query_validation(self):
        self.create()
        status, page, _ = self.call("/reception/api/requests?status=pending_review_demo&limit=1", staff=True)
        self.assertEqual(status, 200)
        self.assertEqual(len(page["requests"]), 1)
        self.assertGreaterEqual(page["counts"]["pending_review_demo"], 1)
        for query in ("limit=bad", "limit=0", "status=unknown", "status=all&status=all", "other=1"):
            self.assertEqual(self.call("/reception/api/requests?" + query, staff=True)[0], 422)

    def test_same_decision_http_retry_is_idempotent(self):
        item, _ = self.create()
        path = "/reception/api/requests/" + item["request_id"] + "/decision"
        self.assertEqual(self.call(path, self.decision(item), staff=True)[0], 200)
        _, retried, _ = self.call(path, self.decision(item), staff=True)
        self.assertTrue(retried["replayed"])
        self.assertEqual(len(retried["history"]), 2)

    def test_key_file_and_traversal_are_not_served(self):
        for path in ("/http.reception-key", "/reception/../../http.reception-key", "/reception/api/key"):
            self.assertIn(self.call(path, staff=True)[0], (404, 422))

    def test_staff_can_add_clearly_attributed_synthetic_example(self):
        status, result, _ = self.call("/reception/api/demo-request", {}, staff=True)
        self.assertEqual(status, 201)
        _, detail, _ = self.call("/reception/api/requests/" + result["request_id"], staff=True)
        self.assertEqual(detail["history"][0]["actor"], "panel_demo")
        self.assertEqual(self.call("/reception/api/demo-request", {"confirmed": True}, staff=True)[0], 422)


if __name__ == "__main__":
    unittest.main()
