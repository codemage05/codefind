import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("codefind.py").resolve()


class SearchTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "client.py"
        self.source.write_text(
            "class Client:\n"
            "    @staticmethod\n"
            "    async def fetch_data():\n"
            "        return 'payload'\n"
            "\n"
            "def parse():\n"
            "    return 1\n"
        )

    def cli(self, *args, success=True):
        result = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.root,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0 if success else 2, result.stderr)
        return result.stdout if success else result.stderr

    def test_locations(self):
        self.cli("index", ".")
        self.assertIn("client.py:2-4  method Client.fetch_data", self.cli("search", "payload"))
        self.assertIn("client.py:1-4  class Client", self.cli("search", "Client"))
        self.assertIn("client.py:6-7  function parse", self.cli("search", "parse"))

    def test_limit_and_skipped_file(self):
        (self.root / "broken.py").write_text("def (")
        self.source.write_text("".join(f"def item_{i}(): pass\n" for i in range(8)))
        self.assertIn("Skipped 1", self.cli("index", "."))
        self.assertEqual(self.cli("search", "item").count("function item_"), 5)

    def test_rebuild_and_rollback(self):
        self.cli("index", ".")
        self.source.write_text("")
        self.cli("index", ".", success=False)
        self.assertIn("Client.fetch_data", self.cli("search", "fetch_data"))
        self.source.write_text("def replacement(): pass\n")
        self.cli("index", ".")
        self.assertIn("No keyword matches", self.cli("search", "payload"))

    def test_invalid_query_and_missing_index(self):
        self.assertIn("index .", self.cli("search", "test", success=False))
        self.cli("index", ".")
        self.assertIn("keywords", self.cli("search", "???", success=False))
