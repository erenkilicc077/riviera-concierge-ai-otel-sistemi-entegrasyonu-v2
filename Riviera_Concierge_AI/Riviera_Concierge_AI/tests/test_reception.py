import json
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.domain import Concierge, DomainError
from app.reception_access import ReceptionAccess, key_path


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "reviews.db"
        self.time = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
        self.api = Concierge(self.path, clock=lambda: self.time)

    def tearDown(self):
        self.tmp.cleanup()

    def create(self, sid="review-chat", **stay):
        quote = self.api.availability({"session_id": sid, "check_in": "2027-01-22",
                                       "check_out": "2027-01-25", "guests": 2, **stay})["options"][0]
        return self.api.create_request({"session_id": sid, "quote_id": quote["quote_id"],
                                        "guest_alias": "DemoGuest", "confirmed": True})

    def review(self, rid, decision="approve", **fields):
        return self.api.review_request(rid, {"decision": decision, "expected_version": 1,
                                            "reason": "Synthetic staff review.", **fields})

    def error(self, code, action):
        with self.assertRaises(DomainError) as caught:
            action()
        self.assertEqual(caught.exception.code, code)

    def test_request_stays_pending_until_staff_decides(self):
        item = self.create()
        detail = self.api.get_staff_request(item["request_id"])
        self.assertEqual(detail["status"], "pending_review_demo")
        self.assertEqual(detail["version"], 1)
        self.assertEqual([e["event_type"] for e in detail["history"]], ["created"])
        self.assertEqual(detail["history"][0]["actor"], "agent_intake")

    def test_approval_is_persisted_with_actor_and_history(self):
        rid = self.create()["request_id"]
        approved = self.review(rid)
        self.assertEqual(approved["status"], "approved_demo")
        self.assertEqual(approved["version"], 2)
        self.assertEqual(approved["reviewer"], "reception-local")
        self.assertEqual([e["event_type"] for e in approved["history"]], ["created", "approved"])
        restarted = Concierge(self.path, clock=lambda: self.time)
        self.assertEqual(restarted.get_staff_request(rid)["history"], approved["history"])

    def test_rejection_has_staff_note_but_guest_cannot_read_it(self):
        rid = self.create()["request_id"]
        self.review(rid, "reject", reason="Private synthetic staff note.")
        guest = self.api.get_request(rid, "review-chat")
        self.assertEqual(guest["status"], "rejected_demo")
        for name in ("decision_reason", "history", "reviewer"):
            self.assertNotIn(name, guest)
        self.assertNotIn("Private synthetic", json.dumps(guest))

    def test_approval_does_not_reserve_inventory_or_change_price(self):
        rid = self.create()["request_id"]
        approved = self.review(rid)
        self.assertFalse(approved["inventory_reserved"])
        self.assertEqual(approved["stay"]["total_tl"], "7500.00")
        options = self.api.availability({"session_id": "new", "check_in": "2027-01-22",
                                         "check_out": "2027-01-25", "guests": 2})["options"]
        self.assertEqual(options[0]["rooms_left"], 5)

    def test_identical_decision_retry_creates_one_event(self):
        rid = self.create()["request_id"]
        self.review(rid)
        retry = self.review(rid)
        self.assertTrue(retry["replayed"])
        self.assertEqual(len(retry["history"]), 2)

    def test_saved_decision_retry_remains_idempotent_after_quote_expiry(self):
        rid = self.create()["request_id"]
        self.review(rid)
        self.time += timedelta(minutes=21)
        self.assertTrue(self.review(rid)["replayed"])

    def test_repeated_intake_returns_actual_reviewed_status(self):
        rid = self.create()["request_id"]
        detail = self.api.get_staff_request(rid)
        self.review(rid)
        result = self.api.create_request({"session_id": "review-chat", "quote_id": detail["quote_id"],
                                          "guest_alias": "DemoGuest", "confirmed": True})
        self.assertEqual(result["status"], "approved_demo")
        self.assertTrue(result["replayed"])

    def test_conflicting_decision_or_note_is_rejected(self):
        rid = self.create()["request_id"]
        self.review(rid)
        self.error("decision_conflict", lambda: self.review(rid, "reject"))
        self.error("decision_conflict", lambda: self.review(rid, reason="Changed reason."))
        self.error("decision_conflict", lambda: self.review(rid, expected_version=2))

    def test_stale_version_cannot_decide(self):
        rid = self.create()["request_id"]
        self.error("stale_request", lambda: self.review(rid, expected_version=2))
        self.assertEqual(self.api.get_staff_request(rid)["status"], "pending_review_demo")

    def test_invalid_versions_and_decision(self):
        rid = self.create()["request_id"]
        for version in (True, "1", 0, -1, 1.0):
            with self.subTest(version=version):
                self.error("invalid_version", lambda: self.review(rid, expected_version=version))
        self.error("invalid_decision", lambda: self.review(rid, decision="confirmed"))

    def test_invalid_staff_notes(self):
        rid = self.create()["request_id"]
        for reason in ("", "  ", "x" * 501, "bad\x00note", None):
            with self.subTest(reason_type=type(reason).__name__):
                self.error("invalid_reason", lambda: self.review(rid, reason=reason))

    def test_client_cannot_supply_actor_price_or_status(self):
        rid = self.create()["request_id"]
        for field in ({"actor": "manager"}, {"total_tl": "1.00"}, {"status": "approved_demo"}):
            self.error("invalid_fields", lambda: self.review(rid, **field))

    def test_expired_quote_cannot_be_approved_but_can_be_rejected(self):
        rid = self.create()["request_id"]
        self.time += timedelta(minutes=20)
        self.error("quote_expired", lambda: self.review(rid))
        self.assertEqual(len(self.api.get_staff_request(rid)["history"]), 1)
        self.assertEqual(self.review(rid, "reject")["status"], "rejected_demo")

    def test_approval_rechecks_current_inventory(self):
        rid = self.create()["request_id"]
        with self.api.connection() as db:
            db.execute("INSERT INTO occupied(room_type,check_in,check_out,quantity) VALUES(?,?,?,?)",
                       ("standard", "2027-01-22", "2027-01-25", 5))
        self.error("no_availability", lambda: self.review(rid))
        self.assertEqual(self.review(rid, "reject")["status"], "rejected_demo")

    def test_approval_rechecks_istanbul_date_before_quote_expires(self):
        self.time = datetime(2027, 1, 1, 20, 55, tzinfo=timezone.utc)
        rid = self.create(check_in="2027-01-01", check_out="2027-01-02")["request_id"]
        self.time += timedelta(minutes=10)
        self.error("past_date", lambda: self.review(rid))

    def test_concurrent_same_decisions_create_one_final_event(self):
        rid = self.create()["request_id"]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.review(rid), range(8)))
        self.assertEqual(sum(not r["replayed"] for r in results), 1)
        self.assertEqual(len(self.api.get_staff_request(rid)["history"]), 2)

    def test_concurrent_opposite_decisions_cannot_both_commit(self):
        rid = self.create()["request_id"]
        def decide(choice):
            try:
                return self.review(rid, choice)["status"]
            except DomainError as error:
                return error.code
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(decide, ("approve", "reject")))
        self.assertEqual(results.count("decision_conflict"), 1)
        self.assertEqual(len(self.api.get_staff_request(rid)["history"]), 2)

    def test_list_counts_filter_and_pagination(self):
        a, b = self.create("one")["request_id"], self.create("two")["request_id"]
        self.create("three")
        self.review(a)
        self.review(b, "reject")
        page = self.api.list_requests("approved_demo", 1, 0)
        self.assertEqual(page["total"], 3)
        self.assertEqual(page["filtered_total"], 1)
        self.assertEqual(page["requests"][0]["request_id"], a)
        self.assertEqual(len(self.api.list_requests("all", 1, 1)["requests"]), 1)
        self.assertEqual(self.api.list_requests("all", 1, 9)["requests"], [])
        self.error("invalid_status", lambda: self.api.list_requests("unknown"))
        self.error("invalid_pagination", lambda: self.api.list_requests(limit=True))
        self.error("invalid_pagination", lambda: self.api.list_requests(offset=-1))

    def test_panel_demo_is_attributed_and_requires_no_model(self):
        item = self.api.create_panel_demo()
        self.assertEqual(item["guest_alias"], "PanelDemo")
        self.assertEqual(self.api.get_staff_request(item["request_id"])["history"][0]["actor"], "panel_demo")

    def test_old_database_migration_keeps_request_and_backfills_once(self):
        item = self.create()
        with self.api.connection() as db:
            quote = tuple(db.execute("SELECT * FROM quotes").fetchone())
            request = tuple(db.execute("""SELECT request_id,session_id,quote_id,guest_alias,
                fingerprint,snapshot,created_at FROM requests""").fetchone())
        old_path = Path(self.tmp.name) / "v1.db"
        with sqlite3.connect(old_path) as db:
            db.executescript("""CREATE TABLE quotes(quote_id TEXT PRIMARY KEY,session_id TEXT NOT NULL,
                snapshot TEXT NOT NULL,created_at TEXT NOT NULL,expires_at TEXT NOT NULL);
                CREATE TABLE requests(request_id TEXT PRIMARY KEY,session_id TEXT NOT NULL,
                quote_id TEXT NOT NULL REFERENCES quotes(quote_id),guest_alias TEXT NOT NULL,
                fingerprint TEXT NOT NULL,snapshot TEXT NOT NULL,created_at TEXT NOT NULL,
                UNIQUE(session_id,quote_id));""")
            db.execute("INSERT INTO quotes VALUES(?,?,?,?,?)", quote)
            db.execute("INSERT INTO requests VALUES(?,?,?,?,?,?,?)", request)
        for _ in range(2):
            migrated = Concierge(old_path, clock=lambda: self.time)
            detail = migrated.get_staff_request(item["request_id"])
            self.assertEqual(detail["stay"], item["stay"])
            self.assertEqual(detail["version"], 1)
            self.assertEqual(len(detail["history"]), 1)
            self.assertEqual(detail["history"][0]["actor"], "legacy_import")
        self.assertEqual(migrated.review_request(item["request_id"],
            {"decision": "approve", "expected_version": 1, "reason": "Migrated demo reviewed."})["status"], "approved_demo")


class ReceptionKeyTests(unittest.TestCase):
    def test_key_persists_with_private_permissions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = key_path(Path(folder) / "demo.db")
            first = ReceptionAccess.from_file(path)
            second = ReceptionAccess.from_file(path)
            url = "http://127.0.0.1:8088/reception"
            self.assertEqual(first.launch_url(url), second.launch_url(url))
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_concurrent_key_initialization_is_atomic(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "demo.reception-key"
            with ThreadPoolExecutor(max_workers=8) as pool:
                urls = list(pool.map(lambda _: ReceptionAccess.from_file(path).launch_url(
                    "http://localhost:8088/reception"), range(8)))
            self.assertEqual(len(set(urls)), 1)
            self.assertEqual(len(list(Path(folder).iterdir())), 1)

    def test_auth_rejects_missing_wrong_or_non_ascii_credentials(self):
        access = ReceptionAccess("T" * 43)
        access.authorize("Bearer " + "T" * 43)
        for credential in (None, "Bearer invalid", "Bearer é"):
            with self.assertRaises(DomainError) as error:
                access.authorize(credential)
            self.assertEqual(error.exception.status, 401)

    def test_launch_credentials_are_only_placed_on_local_fragment(self):
        access = ReceptionAccess("T" * 43)
        for url in ("https://example.com/reception", "http://localhost:8088/reception?token=x",
                    "http://localhost:8088/reception#x", "http://user@localhost:8088/reception",
                    "http://127.0.0.1:bad/reception", "http://localhost:0/reception"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                access.launch_url(url)


if __name__ == "__main__":
    unittest.main()
