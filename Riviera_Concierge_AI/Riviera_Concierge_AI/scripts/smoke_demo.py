"""Exercise the real HTTP API and save one synthetic non-binding demo inquiry."""
import argparse
import json
from urllib.request import Request, urlopen
from uuid import uuid4


def run(base):
    def call(path, payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        request = Request(base.rstrip("/") + path, data=data, headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read())

    assert call("/health")["ok"]
    sid = "smoke-" + uuid4().hex
    stay = call("/demo-examples")["free_stay"]
    options = call("/availability", {"session_id": sid, **stay})["options"]
    assert options, "Expected at least one available demo room."
    chosen = options[0]
    assert chosen["total_minor"] == chosen["nightly_rate_minor"] * chosen["nights"]
    payload = {"session_id": sid, "quote_id": chosen["quote_id"], "guest_alias": "DemoGuest", "confirmed": True}
    saved = call("/requests", payload)
    repeated = call("/requests", payload)
    assert saved["request_id"] == repeated["request_id"] and repeated["replayed"]
    assert call("/requests/" + saved["request_id"] + "?session_id=" + sid)["status"] == "pending_review_demo"
    return {"ok": True, "demo": True, "request_id": saved["request_id"], "stay": stay,
            "total_tl": saved["stay"]["total_tl"], "checks": ["health", "availability", "price", "save", "idempotent_retry", "status"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8088")
    args = parser.parse_args()
    print(json.dumps(run(args.base_url), indent=2))
