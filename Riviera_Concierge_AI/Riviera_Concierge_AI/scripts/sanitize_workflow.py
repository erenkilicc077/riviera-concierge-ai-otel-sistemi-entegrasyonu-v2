"""Remove credential references/instance metadata and reject common secret formats.

This is a publishing aid, not a complete secret scanner. Inspect the output.
"""
import argparse
import copy
import json
import re
from pathlib import Path


def sanitize(workflow):
    result = copy.deepcopy(workflow)
    for key in ["meta", "pinData", "id", "versionId", "createdAt", "updatedAt", "shared", "tags"]:
        result.pop(key, None)
    result["active"] = False
    for node in result.get("nodes", []):
        node.pop("credentials", None)
    serialized = json.dumps(result)
    patterns = [r"nvapi-[A-Za-z0-9_-]{16,}", r"sk-[A-Za-z0-9_-]{20,}", r"Bearer\s+[A-Za-z0-9._-]{16,}"]
    if any(re.search(pattern, serialized) for pattern in patterns):
        raise ValueError("Potential embedded API secret detected. No public output was written. Inspect the export locally.")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.destination.resolve():
        parser.error("Choose a separate destination; keep your original export private.")
    result = sanitize(json.loads(args.source.read_text(encoding="utf-8-sig")))
    args.destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Sanitized export written. Manually inspect it before publishing.")
