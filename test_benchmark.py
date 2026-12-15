import ast
import json
import unittest
from zipfile import ZipFile
from collections import Counter

from benchmark import ROOT, grade, verify_inputs


class BenchmarkTests(unittest.TestCase):
    def test_integrity(self):
        verify_inputs()

    def test_splits_and_evidence(self):
        # Validate source locations independently of the retrieval index.
        # No held-out query is sent to a search function.
        locations = set()
        with ZipFile(ROOT / "requests-source.zip") as source:
            for file in source.namelist():
                if not file.endswith(".py"):
                    continue
                for node in ast.walk(ast.parse(source.read(file))):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        start = min([node.lineno] + [d.lineno for d in node.decorator_list])
                        locations.add((file, node.name, start, node.end_lineno))
        datasets = [((ROOT / "dev.jsonl").read_text(), 3)]
        if (ROOT / "heldout.zip").exists():
            with ZipFile(ROOT / "heldout.zip") as archive:
                datasets.append((archive.read("heldout.jsonl").decode(), 2))
        questions = set()
        ids = set()
        dev_locations = set()
        for data, size in datasets:
            rows = [json.loads(line) for line in data.splitlines()]
            self.assertEqual(Counter(r["category"] for r in rows),
                             dict(exact=2*size, behavior=3*size, flow=3*size, unknown=2*size))
            for row in rows:
                self.assertNotIn(row["id"], ids)
                ids.add(row["id"])
                question = row["question"].casefold().strip()
                self.assertNotIn(question, questions)
                questions.add(question)
                required = row["required"]
                self.assertEqual(bool(required), row["category"] != "unknown")
                self.assertEqual(len({e["file"] for e in required}) > 1, row["category"] == "flow")
                for item in required:
                    key = (item["file"], item["symbol"].split(".")[-1], item["start"], item["end"])
                    self.assertIn(key, locations)
                    first, last = item["evidence"]
                    self.assertTrue(item["start"] <= first <= last <= item["end"])
                    if size == 3:
                        dev_locations.add(key)
                    else:
                        self.assertNotIn(key, dev_locations)

    def test_partial_requires_all_locations(self):
        items = [dict(file=f, start=1, end=4, symbol="send") for f in ("a.py", "b.py")]
        hits = [(f, 1, 4, "function", "send") for f in ("a.py", "b.py")]
        row = dict(required=items)
        self.assertEqual(grade(row, hits[:1])[0], "partial")
        self.assertEqual(grade(row, hits)[0], "complete")
        self.assertEqual(grade(row, [])[0], "miss")
        self.assertEqual(grade(dict(required=[]), hits)[0], "unscored")
