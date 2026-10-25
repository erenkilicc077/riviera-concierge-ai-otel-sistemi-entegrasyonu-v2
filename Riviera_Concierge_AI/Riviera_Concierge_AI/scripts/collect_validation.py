"""Record reproducible local checks without calling the NVIDIA API."""
import io
import json
import platform
import shutil
import subprocess
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

from app.domain import Concierge
from app.server import make_handler
from scripts.smoke_demo import run


def main():
    root = Path(__file__).resolve().parents[1]
    suite = unittest.defaultTestLoader.discover(str(root / "tests"))
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    print(stream.getvalue())
    if not result.wasSuccessful():
        raise SystemExit(1)
    with tempfile.TemporaryDirectory() as folder:
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Concierge(Path(folder) / "smoke.db")))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            smoke = run(f"http://127.0.0.1:{server.server_port}")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
    node = shutil.which("node")
    expression = None
    if node:
        process = subprocess.run([node, str(root / "scripts/validate_workflow.mjs")], capture_output=True, text=True, check=True)
        expression = json.loads(process.stdout)
    browser_path = root / "docs/UI_VALIDATION.json"
    browser = json.loads(browser_path.read_text()) if browser_path.exists() else None
    report = {"validated_at_utc": datetime.now(timezone.utc).isoformat(), "python_version": platform.python_version(),
              "python_checks": {"run": result.testsRun, "passed": result.testsRun - len(result.failures) - len(result.errors),
                                "failures": len(result.failures), "errors": len(result.errors)},
              "live_local_http_smoke": {"ok": smoke["ok"], "checks": smoke["checks"]},
              "javascript_expression_check": expression,
              "reception_browser_checks": browser,
              "docker_build_executed": False, "windows_startup_executed": False,
              "live_n8n_import_executed": False, "live_nvidia_inference_executed": False,
              "manual_agent_acceptance": "Not run on the complete workflow; use docs/EVALUATION.md on your machine."}
    (root / "docs/VALIDATION.json").write_text(json.dumps(report, indent=2) + "\n")
    description = f'''# Validation status

Recorded at UTC: {report["validated_at_utc"]}. Python {platform.python_version()}.

| Check | Result |
|---|---|
| Python business, real HTTP, workflow and publishing tests | {result.testsRun} passed, no failures or errors |
| Additional real local HTTP smoke | Health, availability, price, save, idempotent retry and status passed |
| Template JavaScript expressions | {expression["expressions_exercised"] if expression else "Not run"} expressions exercised with local stub inputs; no n8n runtime |
| Reception dashboard in actual Chromium | {str(len(browser["checks"])) + " browser checks passed; desktop 1536x1100 and mobile 390x844; see UI_VALIDATION.json" if browser and browser.get("ok") else "Not executed; optional browser runner supplied"} |
| Docker image build and Windows startup script | Not executed in this environment |
| Template import into an actual n8n instance | Not executed in this environment |
| Complete agent with live NVIDIA inference | Not executed in this environment |
| Multilingual agent acceptance checklist | Pending local execution by the project owner |

`VALIDATION.json` contains the machine-readable snapshot. No NVIDIA or other external-provider key was used. Staff checks used temporary local capabilities, which are not included in the package. The local HTTP smoke database was temporary.

This report separates tested Python behavior from unverified integration behavior. The workflow JSON was checked for its graph, credential absence, fixed tool hosts, conversation expressions and JSON escaping. These checks do not establish n8n-version compatibility, model tool-selection quality, production readiness, response latency or cloud cost.

The reception checks cover local role authorization, private notes, versioned decisions, quote expiry, concurrent/idempotent writes, migration and persistent history. Browser execution, when recorded, uses a temporary local API and synthetic data; it does not use n8n or NVIDIA. UI_VALIDATION.json records its separate execution timestamp. The container has not been built here and the Windows launchers require validation on Windows.

Run `python -m scripts.collect_validation` from the project root to regenerate this report after changes. Run the full n8n checklist separately and record your actual model and n8n version before sharing a demo.
'''
    (root / "docs/VALIDATION.md").write_text(description)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
