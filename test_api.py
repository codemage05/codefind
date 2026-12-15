import csv
import json
import unittest

from fastapi.testclient import TestClient

from api import app
from release_eval import upstream_labels
from benchmark import ROOT, grade, verify_inputs


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = cls.enterClassContext(TestClient(app))

    def search(self, question):
        response = self.client.post("/api/search", json={"question": question})
        self.assertEqual(response.status_code, 200)
        return response.json()["results"]

    def test_source_and_health(self):
        self.assertIn("Search the codebase", self.client.get("/").text)
        self.assertIn("/api/search", self.client.get("/client.js").text)
        stats = self.client.get("/api/health").json()
        self.assertEqual((stats["files"], stats["definitions"]), (18, 284))
        top = self.search("dispatch_hook")[0]
        self.assertEqual(top["id"], "hooks.py:22")
        source = self.client.get("/api/symbols/" + top["id"]).json()["lines"]
        self.assertEqual(len(source), top["end"] - top["start"] + 1)
        self.assertIn("hook_data = _hook_data", source[32 - top["start"]])

    def test_empty_query_and_unknown_location(self):
        for query in ["", "!!!", "  ", "x" * 301]:
            self.assertEqual(self.client.post("/api/search", json={"question": query}).status_code, 422)
        self.assertEqual(self.search("zzznoresults"), [])
        for path in ["/api/symbols/invalid", "/api/symbols/hooks.py:9999", "/heldout.zip", "/peers.jsonl"]:
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_log_omits_question(self):
        with self.assertLogs("uvicorn.error", level="INFO") as logs:
            self.search("aPrivateString")
        data = json.loads(logs.records[-1].getMessage())
        self.assertEqual(data["hits"], 0)
        self.assertIn("search_ms", data)
        self.assertNotIn("aPrivateString", str(data))

    def test_no_retrieval_regressions(self):
        """Reject per-question losses even if another question improves."""
        verify_inputs()
        with (ROOT / "dev-results.csv").open(newline="") as report:
            baseline = {r["id"]: r["status"] for r in csv.DictReader(report)}
        self.assertEqual(sum(status == "complete" for status in baseline.values()), 22)
        scores = {"miss": 0, "partial": 1, "complete": 2}
        cases = [json.loads(line) for line in (ROOT / "dev.jsonl").read_text().splitlines()]
        for row in upstream_labels(cases):
            with self.subTest(question=row["id"]):
                hits = self.search(row["question"])
                self.assertLessEqual(len(hits), 5)
                locations = [(h["path"], h["start"], h["end"], h["kind"], h["name"]) for h in hits]
                status, ranks = grade(row, locations)
                if row["required"]:
                    self.assertGreaterEqual(scores[status], scores[baseline[row["id"]]])
                    if row["id"] == "D16":
                        self.assertGreaterEqual(sum(rank is not None for rank in ranks), 2)
                else:
                    self.assertEqual(status, "unscored")
