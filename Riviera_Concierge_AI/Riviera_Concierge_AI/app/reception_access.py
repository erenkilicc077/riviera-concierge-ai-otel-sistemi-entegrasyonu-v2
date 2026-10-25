"""Local receptionist capability; never give this key to an LLM or its tools."""
from __future__ import annotations

import argparse
import os
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from .domain import DomainError

TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{43}\Z")


def key_path(database: str | Path) -> Path:
    return Path(database).with_suffix(".reception-key")


class ReceptionAccess:
    actor = "reception-local"

    def __init__(self, token: str):
        if not TOKEN_RE.fullmatch(token):
            raise ValueError("Reception key must be a 32-byte URL-safe token.")
        self._token = token

    @classmethod
    def from_file(cls, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            # Write the complete key privately, then atomically claim the path.
            # A second process must never observe an empty/partial key file.
            temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
            try:
                descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(descriptor, "w", encoding="ascii") as stream:
                    stream.write(secrets.token_urlsafe(32))
                try:
                    os.link(temporary, path)
                except FileExistsError:
                    pass
            finally:
                temporary.unlink(missing_ok=True)
        return cls(path.read_text(encoding="ascii").strip())

    def authorize(self, authorization: str | None):
        expected = ("Bearer " + self._token).encode("ascii")
        supplied = (authorization or "").encode("utf-8")
        if not secrets.compare_digest(supplied, expected):
            raise DomainError("reception_unauthorized", "A valid local receptionist key is required.", 401)

    def launch_url(self, url: str):
        parsed = urlsplit(url)
        port = parsed.port
        if (parsed.scheme != "http" or parsed.hostname not in ("localhost", "127.0.0.1")
                or parsed.path != "/reception" or parsed.query or parsed.fragment
                or parsed.username is not None or (port is not None and not 1 <= port <= 65535)):
            raise ValueError("Use a local http://127.0.0.1:PORT/reception URL.")
        return url + "#token=" + self._token


def main():
    parser = argparse.ArgumentParser(description="Produce a private local panel launch URL. Do not publish the output.")
    parser.add_argument("--url", default="http://127.0.0.1:8088/reception")
    args = parser.parse_args()
    database = os.environ.get("DATABASE_PATH", str(Path("runtime") / "riviera.db"))
    print(ReceptionAccess.from_file(key_path(database)).launch_url(args.url))


if __name__ == "__main__":
    main()
