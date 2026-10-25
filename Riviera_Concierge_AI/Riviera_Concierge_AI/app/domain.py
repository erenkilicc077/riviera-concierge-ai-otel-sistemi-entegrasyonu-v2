"""Validated demo quotes and non-binding requests, backed by SQLite.

No LLM or network call is needed for the business rules. Prices use integer
kuruş, stays are [check_in, check_out), and request retries are idempotent.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from uuid import uuid4

VERSION = "2.0.0"
SESSION_RE = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")
ISTANBUL = timezone(timedelta(hours=3))
STATUSES = ("pending_review_demo", "approved_demo", "rejected_demo")


class DomainError(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def require_fields(body: object, required: set[str]) -> dict:
    if not isinstance(body, dict) or set(body) != required:
        raise DomainError("invalid_fields", "Send exactly these fields: " + ", ".join(sorted(required)))
    return body


def session(value: object) -> str:
    if not isinstance(value, str) or not SESSION_RE.fullmatch(value):
        raise DomainError("invalid_session", "session_id must be a 1-128 character opaque chat session ID.")
    return value


def iso_date(value: object) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise DomainError("invalid_date", "Dates must use YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise DomainError("invalid_date", "The calendar date does not exist.") from exc


def money(minor: int) -> str:
    return f"{minor // 100}.{minor % 100:02d}"


class Concierge:
    def __init__(self, database: str | Path, hotel_path: str | Path | None = None,
                 clock: Callable[[], datetime] | None = None):
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.hotel = json.loads(Path(hotel_path or Path(__file__).resolve().parents[1] / "data/hotel.json").read_text(encoding="utf-8"))
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self._initialize()

    def now(self) -> datetime:
        value = self.clock()
        if value.tzinfo is None:
            raise RuntimeError("The clock must return a timezone-aware datetime.")
        return value.astimezone(timezone.utc)

    def today(self) -> date:
        return self.now().astimezone(ISTANBUL).date()

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.database, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
        except Exception:
            if db.in_transaction:
                db.rollback()
            raise
        finally:
            db.close()

    def _initialize(self):
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS occupied (
                  id INTEGER PRIMARY KEY, room_type TEXT NOT NULL,
                  check_in TEXT NOT NULL, check_out TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0));
                CREATE TABLE IF NOT EXISTS quotes (
                  quote_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, snapshot TEXT NOT NULL,
                  created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS requests (
                  request_id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
                  quote_id TEXT NOT NULL REFERENCES quotes(quote_id),
                  guest_alias TEXT NOT NULL, fingerprint TEXT NOT NULL, snapshot TEXT NOT NULL,
                  created_at TEXT NOT NULL, UNIQUE(session_id, quote_id));
            """)
            db.execute("BEGIN IMMEDIATE")
            # Migrate v1 databases in place. Original quotes and requests remain.
            columns = {row["name"] for row in db.execute("PRAGMA table_info(requests)")}
            for name, definition in {
                "status": "TEXT NOT NULL DEFAULT 'pending_review_demo' CHECK(status IN ('pending_review_demo','approved_demo','rejected_demo'))",
                "version": "INTEGER NOT NULL DEFAULT 1",
                "reviewed_at": "TEXT",
                "reviewer": "TEXT NOT NULL DEFAULT ''",
                "decision_reason": "TEXT NOT NULL DEFAULT ''",
            }.items():
                if name not in columns:
                    db.execute(f"ALTER TABLE requests ADD COLUMN {name} {definition}")
            db.execute("""CREATE TABLE IF NOT EXISTS request_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL REFERENCES requests(request_id),
                event_type TEXT NOT NULL CHECK(event_type IN ('created','approved','rejected')),
                actor TEXT NOT NULL, created_at TEXT NOT NULL,
                from_status TEXT, to_status TEXT NOT NULL, details TEXT NOT NULL,
                UNIQUE(request_id, event_type))""")
            db.execute("""INSERT INTO request_events
                (request_id,event_type,actor,created_at,from_status,to_status,details)
                SELECT request_id,'created','legacy_import',created_at,NULL,'pending_review_demo',
                       '{"migrated":true,"note":"Creation reconstructed from the v1 request record."}'
                FROM requests r WHERE NOT EXISTS
                (SELECT 1 FROM request_events e WHERE e.request_id=r.request_id AND e.event_type='created')""")
            if db.execute("SELECT value FROM metadata WHERE key='seed_date'").fetchone() is None:
                today = self.today()
                db.execute("INSERT INTO metadata VALUES ('seed_date', ?)", (today.isoformat(),))
                for room, start, end, quantity in [("suite", 7, 10, 1), ("family", 15, 18, 2), ("standard", 7, 9, 3)]:
                    db.execute("INSERT INTO occupied(room_type,check_in,check_out,quantity) VALUES(?,?,?,?)",
                               (room, (today + timedelta(days=start)).isoformat(), (today + timedelta(days=end)).isoformat(), quantity))
            db.commit()

    def health(self):
        with self.connection() as db:
            db.execute("SELECT 1").fetchone()
        return {"ok": True, "version": VERSION, "demo": True}

    def hotel_info(self):
        result = {k: v for k, v in self.hotel.items() if k != "room_types"}
        result.update({"demo": True, "today_istanbul": self.today().isoformat(),
                       "timezone": "Europe/Istanbul (UTC+03:00)", "max_nights": 30,
                       "max_guests_per_request": 4, "single_room_only": True,
                       "request_policy": "Non-binding demo inquiry. No room hold, payment or real hotel booking.",
                       "unknown_information_policy": "null or absent means unknown; never infer a price or service.",
                       "room_types": [{k: v for k, v in room.items() if k != "inventory"} for room in self.hotel["room_types"]]})
        return result

    def demo_examples(self):
        with self.connection() as db:
            seeded = date.fromisoformat(db.execute("SELECT value FROM metadata WHERE key='seed_date'").fetchone()[0])
        free = max(self.today(), seeded) + timedelta(days=21)
        return {"demo": True, "today": self.today().isoformat(), "seed_date": seeded.isoformat(),
                "free_stay": {"check_in": free.isoformat(), "check_out": (free + timedelta(days=3)).isoformat(), "guests": 2},
                "seeded_sold_out_suite": {"check_in": (seeded + timedelta(days=7)).isoformat(),
                                           "check_out": (seeded + timedelta(days=8)).isoformat(), "guests": 2},
                "note": "Seeded occupancy stays fixed when the database restarts. Check whether seeded dates are still in the future."}

    def _stay(self, body):
        start, end = iso_date(body["check_in"]), iso_date(body["check_out"])
        nights = (end - start).days
        if not 1 <= nights <= 30:
            raise DomainError("invalid_stay", "check_out must be 1 to 30 nights after check_in.")
        if start < self.today():
            raise DomainError("past_date", "check_in cannot be in the past.")
        if end > self.today() + timedelta(days=365):
            raise DomainError("outside_horizon", "check_out must be within the next 365 days.")
        guests = body["guests"]
        if type(guests) is not int or not 1 <= guests <= 4:
            raise DomainError("invalid_guests", "guests must be an integer between 1 and 4. This demo quotes one room.")
        return start, end, nights, guests

    def _rooms_left(self, db, room, start, end):
        occupied = db.execute("SELECT check_in, check_out, quantity FROM occupied WHERE room_type=? AND check_in<? AND check_out>?",
                              (room["id"], end.isoformat(), start.isoformat())).fetchall()
        peak = 0
        for offset in range((end - start).days):
            day = (start + timedelta(days=offset)).isoformat()
            peak = max(peak, sum(row["quantity"] for row in occupied if row["check_in"] <= day < row["check_out"]))
        return max(0, room["inventory"] - peak)

    def availability(self, body: object):
        body = require_fields(body, {"session_id", "check_in", "check_out", "guests"})
        sid = session(body["session_id"])
        start, end, nights, guests = self._stay(body)
        now = self.now()
        expires = now + timedelta(minutes=20)
        choices = []
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM quotes WHERE expires_at<? AND quote_id NOT IN (SELECT quote_id FROM requests)", (now.isoformat(),))
            for room in self.hotel["room_types"]:
                left = self._rooms_left(db, room, start, end)
                if room["capacity"] < guests or left == 0:
                    continue
                total = room["nightly_rate_minor"] * nights
                quote = {"room_type": room["id"], "room_name": room["name"], "capacity": room["capacity"],
                         "check_in": start.isoformat(), "check_out": end.isoformat(), "nights": nights, "guests": guests,
                         "currency": "TRY", "nightly_rate_minor": room["nightly_rate_minor"],
                         "nightly_rate_tl": money(room["nightly_rate_minor"]), "total_minor": total,
                         "total_tl": money(total)}
                qid = "Q-" + uuid4().hex
                db.execute("INSERT INTO quotes VALUES(?,?,?,?,?)", (qid, sid, json.dumps(quote), now.isoformat(), expires.isoformat()))
                choices.append({**quote, "quote_id": qid, "rooms_left": left, "expires_at": expires.isoformat()})
            db.commit()
        return {"demo": True, "check_in": start.isoformat(), "check_out": end.isoformat(), "guests": guests,
                "options": choices, "quote_is_room_hold": False,
                "message": "Quotes use synthetic fixed rates. A saved request does not reserve inventory.",
                "unavailable_message": "No single room matches the supplied dates and guest count." if not choices else None}

    def create_request(self, body: object, *, origin: str = "agent_intake"):
        # origin is trusted application metadata, never an accepted JSON field.
        if origin not in ("agent_intake", "panel_demo"):
            raise ValueError("Unsupported request origin.")
        body = require_fields(body, {"session_id", "quote_id", "guest_alias", "confirmed"})
        sid = session(body["session_id"])
        qid, alias = body["quote_id"], body["guest_alias"]
        if not isinstance(qid, str) or not re.fullmatch(r"Q-[a-f0-9]{32}", qid):
            raise DomainError("invalid_quote", "Use the exact quote_id returned by availability.")
        if not isinstance(alias, str) or not 1 <= len(alias.strip()) <= 60 or any(ord(c) < 32 for c in alias):
            raise DomainError("invalid_alias", "Use a 1-60 character demo alias without control characters.")
        alias = alias.strip()
        if body["confirmed"] is not True:
            raise DomainError("confirmation_required", "Ask the guest to confirm saving a non-binding demo request.", 409)
        fingerprint = hashlib.sha256(json.dumps({"alias": alias, "quote": qid}, sort_keys=True).encode()).hexdigest()
        now = self.now()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            quote = db.execute("SELECT * FROM quotes WHERE quote_id=? AND session_id=?", (qid, sid)).fetchone()
            if quote is None:
                raise DomainError("quote_not_found", "Quote unavailable for this chat. Check availability again.", 404)
            existing = db.execute("SELECT * FROM requests WHERE session_id=? AND quote_id=?", (sid, qid)).fetchone()
            if existing is not None:
                if existing["fingerprint"] != fingerprint:
                    raise DomainError("request_conflict", "This quote already has a request with a different alias.", 409)
                db.commit()
                return self._request_view(existing, replayed=True)
            if datetime.fromisoformat(quote["expires_at"]) <= now:
                raise DomainError("quote_expired", "Quote expired. Check availability and confirm the new quote.", 409)
            snap = json.loads(quote["snapshot"])
            if iso_date(snap["check_in"]) < self.today():
                raise DomainError("past_date", "The quoted check-in date is now in the past.", 409)
            room = next(r for r in self.hotel["room_types"] if r["id"] == snap["room_type"])
            if self._rooms_left(db, room, iso_date(snap["check_in"]), iso_date(snap["check_out"])) == 0:
                raise DomainError("no_availability", "No demo availability remains. Check availability again.", 409)
            rid = "RIV-" + uuid4().hex
            db.execute("""INSERT INTO requests
                (request_id,session_id,quote_id,guest_alias,fingerprint,snapshot,created_at)
                VALUES(?,?,?,?,?,?,?)""", (rid, sid, qid, alias, fingerprint, quote["snapshot"], now.isoformat()))
            self._event(db, rid, "created", origin, now, None, "pending_review_demo",
                        {"version": 1, "guest_confirmation": "model_supplied_flag"})
            row = db.execute("SELECT * FROM requests WHERE request_id=?", (rid,)).fetchone()
            db.commit()
            return self._request_view(row)

    @staticmethod
    def _request_view(row, replayed=False):
        messages = {
            "pending_review_demo": "Demo inquiry awaits local receptionist review.",
            "approved_demo": "A local receptionist approved this demo inquiry.",
            "rejected_demo": "A local receptionist rejected this demo inquiry.",
        }
        return {"demo": True, "request_id": row["request_id"], "status": row["status"],
                "guest_alias": row["guest_alias"], "stay": json.loads(row["snapshot"]),
                "created_at": row["created_at"], "replayed": replayed, "inventory_reserved": False,
                "version": row["version"], "reviewed_at": row["reviewed_at"],
                "message": messages[row["status"]] + " No room hold, real hotel booking, payment or external notification."}

    def get_request(self, request_id: str, session_id: object):
        sid = session(session_id)
        with self.connection() as db:
            row = db.execute("SELECT * FROM requests WHERE request_id=? AND session_id=?", (request_id, sid)).fetchone()
        if row is None:
            raise DomainError("request_not_found", "Request unavailable for this chat.", 404)
        return self._request_view(row)

    @staticmethod
    def _event(db, rid, kind, actor, now, previous, following, details):
        db.execute("""INSERT INTO request_events
            (request_id,event_type,actor,created_at,from_status,to_status,details)
            VALUES(?,?,?,?,?,?,?)""",
                   (rid, kind, actor, now.isoformat(), previous, following, json.dumps(details, ensure_ascii=False)))

    @staticmethod
    def _staff_row(db, request_id):
        if not isinstance(request_id, str) or not re.fullmatch(r"RIV-[a-f0-9]{32}", request_id):
            raise DomainError("invalid_request_id", "Use the exact RIV- request identifier.")
        row = db.execute("""SELECT r.*, q.expires_at AS quote_expires_at
            FROM requests r JOIN quotes q ON q.quote_id=r.quote_id WHERE r.request_id=?""",
                         (request_id,)).fetchone()
        if row is None:
            raise DomainError("request_not_found", "Demo request not found.", 404)
        return row

    def _staff_view(self, row, *, replayed=False):
        return {**self._request_view(row, replayed), "quote_id": row["quote_id"],
                "quote_expires_at": row["quote_expires_at"], "reviewer": row["reviewer"],
                "decision_reason": row["decision_reason"]}

    def _staff_detail(self, db, row, *, replayed=False):
        history = []
        for event in db.execute("SELECT * FROM request_events WHERE request_id=? ORDER BY event_id",
                                (row["request_id"],)):
            history.append({"event_id": event["event_id"], "event_type": event["event_type"],
                            "actor": event["actor"], "created_at": event["created_at"],
                            "from_status": event["from_status"], "to_status": event["to_status"],
                            "details": json.loads(event["details"])})
        return {**self._staff_view(row, replayed=replayed), "history": history,
                "server_time": self.now().isoformat()}

    def list_requests(self, status="all", limit=50, offset=0):
        """Staff-only queue; the HTTP transport must authenticate the caller."""
        if status not in ("all", *STATUSES):
            raise DomainError("invalid_status", "Unknown review status.")
        if type(limit) is not int or not 1 <= limit <= 100 or type(offset) is not int or offset < 0:
            raise DomainError("invalid_pagination", "limit must be 1-100; offset must be non-negative.")
        where = "" if status == "all" else " WHERE r.status=?"
        values = () if status == "all" else (status,)
        with self.connection() as db:
            db.execute("BEGIN")
            counts = {name: 0 for name in STATUSES}
            for row in db.execute("SELECT status,COUNT(*) AS count FROM requests GROUP BY status"):
                counts[row["status"]] = row["count"]
            total = sum(counts.values())
            rows = db.execute("""SELECT r.*,q.expires_at AS quote_expires_at
                FROM requests r JOIN quotes q ON q.quote_id=r.quote_id""" + where +
                              " ORDER BY r.created_at DESC,r.request_id DESC LIMIT ? OFFSET ?",
                              (*values, limit, offset)).fetchall()
            db.commit()
        return {"demo": True, "requests": [self._staff_view(row) for row in rows], "counts": counts,
                "total": total, "filtered_total": total if status == "all" else counts[status],
                "limit": limit, "offset": offset, "server_time": self.now().isoformat()}

    def get_staff_request(self, request_id):
        with self.connection() as db:
            db.execute("BEGIN")
            result = self._staff_detail(db, self._staff_row(db, request_id))
            db.commit()
        return result

    def review_request(self, request_id, body: object, *, actor="reception-local"):
        """One immutable staff decision. Actor is supplied by authenticated transport."""
        body = require_fields(body, {"decision", "expected_version", "reason"})
        decision, expected, reason = body["decision"], body["expected_version"], body["reason"]
        if decision not in ("approve", "reject"):
            raise DomainError("invalid_decision", "Choose approve or reject.")
        if type(expected) is not int or expected < 1:
            raise DomainError("invalid_version", "expected_version must be a positive integer.")
        if (not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 500 or
                any(ord(c) < 32 and c not in "\n\t" for c in reason)):
            raise DomainError("invalid_reason", "Use a 1-500 character staff-only decision note.")
        if not isinstance(actor, str) or not re.fullmatch(r"[a-z0-9_-]{1,40}", actor):
            raise ValueError("Invalid trusted actor.")
        reason = reason.strip()
        target = "approved_demo" if decision == "approve" else "rejected_demo"
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._staff_row(db, request_id)
            if row["status"] != "pending_review_demo":
                if (row["status"] == target and expected == row["version"] - 1
                        and row["decision_reason"] == reason and row["reviewer"] == actor):
                    result = self._staff_detail(db, row, replayed=True)
                    db.commit()
                    return result
                raise DomainError("decision_conflict", "This request already has a different or newer decision.", 409)
            if expected != row["version"]:
                raise DomainError("stale_request", "Request version changed. Reload and review its current details.", 409)
            now = self.now()
            if decision == "approve":
                if datetime.fromisoformat(row["quote_expires_at"]) <= now:
                    raise DomainError("quote_expired", "Quote expired. Ask the guest for a fresh quote and new request.", 409)
                snap = json.loads(row["snapshot"])
                start, end = iso_date(snap["check_in"]), iso_date(snap["check_out"])
                if start < self.today():
                    raise DomainError("past_date", "The quoted check-in is now in the past.", 409)
                room = next(r for r in self.hotel["room_types"] if r["id"] == snap["room_type"])
                if self._rooms_left(db, room, start, end) == 0:
                    raise DomainError("no_availability", "No demo room remains for these dates. Obtain a fresh quote.", 409)
            db.execute("""UPDATE requests SET status=?,version=version+1,reviewed_at=?,reviewer=?,decision_reason=?
                WHERE request_id=? AND version=?""",
                       (target, now.isoformat(), actor, reason, request_id, expected))
            self._event(db, request_id, "approved" if decision == "approve" else "rejected",
                        actor, now, row["status"], target, {"reason": reason, "version": expected + 1})
            result = self._staff_detail(db, self._staff_row(db, request_id))
            db.commit()
            return result

    def create_panel_demo(self):
        """Create one clearly synthetic inquiry from the authenticated panel."""
        stay = self.demo_examples()["free_stay"]
        sid = "panel-demo-" + uuid4().hex
        choices = self.availability({"session_id": sid, **stay})["options"]
        if not choices:
            raise DomainError("no_availability", "No room available for the example dates.", 409)
        return self.create_request({"session_id": sid, "quote_id": choices[0]["quote_id"],
                                    "guest_alias": "PanelDemo", "confirmed": True}, origin="panel_demo")
