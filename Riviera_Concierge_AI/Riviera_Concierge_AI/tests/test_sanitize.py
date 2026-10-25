import unittest
from scripts.sanitize_workflow import sanitize


class PublishTests(unittest.TestCase):
    def test_credential_references_and_pinned_data_removed(self):
        original = {"active": True, "meta": {"instanceId": "private"}, "pinData": {"chat": [{"chatInput": "private"}]},
                    "nodes": [{"name": "model", "credentials": {"nvidiaApi": {"id": "private", "name": "private"}}}]}
        public = sanitize(original)
        self.assertNotIn("meta", public)
        self.assertNotIn("pinData", public)
        self.assertNotIn("credentials", public["nodes"][0])
        self.assertFalse(public["active"])
        self.assertTrue(original["active"])

    def test_hardcoded_token_rejected(self):
        with self.assertRaises(ValueError):
            sanitize({"nodes": [{"parameters": {"apiKey": "nvapi-" + "A" * 40}}]})

    def test_clean_workflow_keeps_business_configuration(self):
        self.assertEqual(sanitize({"nodes": [{"parameters": {"url": "http://riviera-api:8000/hotel"}}]})["nodes"][0]["parameters"]["url"], "http://riviera-api:8000/hotel")
