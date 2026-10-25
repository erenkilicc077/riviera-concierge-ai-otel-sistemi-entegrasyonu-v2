import json
import re
import unittest
from pathlib import Path

from scripts.build_workflow import build


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads((Path(__file__).resolve().parents[1] / "workflows/riviera-concierge-nvidia.json").read_text(encoding="utf-8"))

    def test_no_secrets_credentials_or_pinned_chat_data(self):
        serialized = json.dumps(self.workflow)
        self.assertFalse(re.search(r"nvapi-[A-Za-z0-9_-]{16,}", serialized))
        self.assertFalse(self.workflow["pinData"])
        for node in self.workflow["nodes"]:
            self.assertNotIn("credentials", node)

    def test_template_is_inactive_and_chat_is_not_public(self):
        self.assertIs(self.workflow["active"], False)
        trigger = next(n for n in self.workflow["nodes"] if n["type"].endswith("chatTrigger"))
        self.assertIs(trigger["parameters"]["public"], False)

    def test_connections_and_ids_are_well_formed(self):
        names = {n["name"] for n in self.workflow["nodes"]}
        self.assertEqual(len(names), len(self.workflow["nodes"]))
        self.assertEqual(len({n["id"] for n in self.workflow["nodes"]}), len(names))
        for source, ports in self.workflow["connections"].items():
            self.assertIn(source, names)
            for groups in ports.values():
                for group in groups:
                    for target in group:
                        self.assertIn(target["node"], names)

    def test_tools_have_fixed_host_and_chat_scoped_session(self):
        for node in self.workflow["nodes"]:
            if node["type"] != "n8n-nodes-base.httpRequestTool":
                continue
            p = node["parameters"]
            self.assertIn("http://riviera-api:8000", p["url"])
            if "jsonBody" in p:
                self.assertIn("JSON.stringify", p["jsonBody"])
                self.assertIn("first().json.sessionId", p["jsonBody"])
                self.assertNotIn("$fromAI(\"session_id\"", p["jsonBody"])

    def test_checked_in_template_matches_builder(self):
        self.assertEqual(self.workflow, build())

    def test_agent_has_no_staff_decision_tool_or_staff_key(self):
        for node in self.workflow["nodes"]:
            if node["type"] == "n8n-nodes-base.httpRequestTool":
                self.assertNotIn("/reception", node["parameters"]["url"])
        prompt = next(n for n in self.workflow["nodes"] if n["name"] == "Riviera Concierge")["parameters"]["options"]["systemMessage"]
        self.assertIn("approved_demo", prompt)
        self.assertIn("cannot approve or reject", prompt)


if __name__ == "__main__":
    unittest.main()
