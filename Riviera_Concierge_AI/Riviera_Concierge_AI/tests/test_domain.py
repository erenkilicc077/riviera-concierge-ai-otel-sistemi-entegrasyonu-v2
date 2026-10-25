import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.domain import Concierge, DomainError


class DomainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "demo.db"
        self.time = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
        self.api = Concierge(self.path, clock=lambda: self.time)

    def tearDown(self):
        self.tmp.cleanup()

    def search(self, **changes):
        payload = dict(session_id="test-session", check_in="2027-01-22", check_out="2027-01-25", guests=2)
        payload.update(changes)
        return self.api.availability(payload)

    def request(self, **changes):
        quote = self.search()["options"][0]
        payload = dict(session_id="test-session", quote_id=quote["quote_id"], guest_alias="DemoGuest", confirmed=True)
        payload.update(changes)
        return payload

    def expect_error(self, code, fn, *args):
        with self.assertRaises(DomainError) as raised:
            fn(*args)
        self.assertEqual(raised.exception.code, code)

    def test_three_night_price_is_server_calculated(self):
        standard = self.search()["options"][0]
        self.assertEqual(standard["total_tl"], "7500.00")
        self.assertEqual(standard["total_minor"], 750000)
        self.assertEqual(standard["nights"], 3)

    def test_four_guests_get_only_family_room(self):
        self.assertEqual([x["room_type"] for x in self.search(guests=4)["options"]], ["family"])

    def test_sold_out_suite_is_excluded(self):
        options = self.search(check_in="2027-01-08", check_out="2027-01-09")["options"]
        self.assertNotIn("suite", [x["room_type"] for x in options])
        self.assertEqual(options[0]["rooms_left"], 2)

    def test_departure_date_is_exclusive(self):
        options = self.search(check_in="2027-01-11", check_out="2027-01-12")["options"]
        self.assertIn("suite", [x["room_type"] for x in options])

    def test_disjoint_occupied_nights_are_not_added_together(self):
        with self.api.connection() as db:
            db.executemany("INSERT INTO occupied(room_type,check_in,check_out,quantity) VALUES(?,?,?,?)", [
                ("standard", "2027-01-22", "2027-01-23", 3),
                ("standard", "2027-01-23", "2027-01-24", 3)])
        self.assertEqual(self.search()["options"][0]["rooms_left"], 2)

    def test_no_capacity_returns_empty_options(self):
        result = self.search(guests=4, check_in="2027-01-16", check_out="2027-01-17")
        self.assertEqual(result["options"], [])

    def test_invalid_calendar_date(self):
        self.expect_error("invalid_date", lambda: self.search(check_in="2027-02-30"))

    def test_non_iso_date(self):
        self.expect_error("invalid_date", lambda: self.search(check_in="22/01/2027"))

    def test_same_day_departure_rejected(self):
        self.expect_error("invalid_stay", lambda: self.search(check_out="2027-01-22"))

    def test_reversed_dates_rejected(self):
        self.expect_error("invalid_stay", lambda: self.search(check_out="2027-01-21"))

    def test_past_dates_rejected(self):
        self.expect_error("past_date", lambda: self.search(check_in="2026-12-29", check_out="2026-12-31"))

    def test_maximum_stay(self):
        self.expect_error("invalid_stay", lambda: self.search(check_out="2027-02-22"))

    def test_horizon(self):
        self.expect_error("outside_horizon", lambda: self.search(check_in="2028-01-02", check_out="2028-01-03"))

    def test_invalid_guest_types_and_limits(self):
        for guests in [True, "2", 2.0, 0, -1, 5, None]:
            with self.subTest(guests=guests):
                self.expect_error("invalid_guests", lambda: self.search(guests=guests))

    def test_invalid_session(self):
        self.expect_error("invalid_session", lambda: self.search(session_id="../../other chat"))

    def test_price_cannot_be_injected_into_search(self):
        self.expect_error("invalid_fields", lambda: self.search(total_tl="1.00"))

    def test_confirmed_demo_request_is_persisted(self):
        result = self.api.create_request(self.request())
        self.assertEqual(result["status"], "pending_review_demo")
        self.assertFalse(result["inventory_reserved"])
        self.assertEqual(result["stay"]["total_tl"], "7500.00")
        self.assertEqual(self.api.get_request(result["request_id"], "test-session")["request_id"], result["request_id"])

    def test_unconfirmed_request_rejected(self):
        self.expect_error("confirmation_required", self.api.create_request, self.request(confirmed=False))

    def test_string_true_is_not_confirmation(self):
        self.expect_error("confirmation_required", self.api.create_request, self.request(confirmed="true"))

    def test_other_chat_cannot_use_quote(self):
        self.expect_error("quote_not_found", self.api.create_request, self.request(session_id="other-chat"))

    def test_other_chat_cannot_read_request(self):
        result = self.api.create_request(self.request())
        self.expect_error("request_not_found", self.api.get_request, result["request_id"], "other-chat")

    def test_expired_quote(self):
        body = self.request()
        self.time += timedelta(minutes=21)
        self.expect_error("quote_expired", self.api.create_request, body)

    def test_price_cannot_be_forged_in_request(self):
        self.expect_error("invalid_fields", self.api.create_request, self.request(total_tl="1.00"))

    def test_repeated_request_has_one_id(self):
        body = self.request()
        first, second = self.api.create_request(body), self.api.create_request(body)
        self.assertEqual(first["request_id"], second["request_id"])
        self.assertTrue(second["replayed"])

    def test_retry_of_saved_request_works_after_quote_expiry(self):
        body = self.request()
        first = self.api.create_request(body)
        self.time += timedelta(minutes=21)
        self.assertEqual(self.api.create_request(body)["request_id"], first["request_id"])

    def test_conflicting_alias_does_not_create_second_request(self):
        body = self.request()
        self.api.create_request(body)
        self.expect_error("request_conflict", self.api.create_request, {**body, "guest_alias": "Different"})

    def test_concurrent_retries_create_one_row(self):
        body = self.request()
        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(lambda _: self.api.create_request(body), range(8)))
        self.assertEqual(len({r["request_id"] for r in results}), 1)
        with self.api.connection() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM requests").fetchone()[0], 1)

    def test_requests_are_not_room_holds(self):
        before = self.search()["options"][0]["rooms_left"]
        self.api.create_request(self.request())
        self.assertEqual(self.search()["options"][0]["rooms_left"], before)

    def test_database_survives_service_restart(self):
        result = self.api.create_request(self.request())
        restarted = Concierge(self.path, clock=lambda: self.time)
        self.assertEqual(restarted.get_request(result["request_id"], "test-session")["stay"], result["stay"])
        with restarted.connection() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM occupied").fetchone()[0], 3)

    def test_alias_with_sql_punctuation_is_data(self):
        body = self.request(guest_alias="Demo'; DROP TABLE requests; --")
        result = self.api.create_request(body)
        self.assertEqual(result["guest_alias"], body["guest_alias"])
        self.assertTrue(self.api.health()["ok"])

    def test_istanbul_calendar_date(self):
        self.time = datetime(2027, 1, 1, 22, tzinfo=timezone.utc)
        self.assertEqual(self.api.hotel_info()["today_istanbul"], "2027-01-02")

    def test_unknown_hotel_price_is_explicitly_unknown(self):
        self.assertIsNone(self.api.hotel_info()["airport_transfer_price"])


if __name__ == "__main__":
    unittest.main()
