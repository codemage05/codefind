"""Verify every exported definition against the pinned source and the API."""
import ast
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import app
from export_demo import export_index
from git_source import github_slug
from snapshot import MANIFEST, Revision, bundled_files


class RevisionTests(unittest.TestCase):
    def test_every_permalink_and_excerpt(self):
        commit = "0e322af87745eff34caffe4df68456ebc20d9068"
        files = bundled_files()
        exported = export_index()
        self.assertEqual(set(exported["files"]), set(files))
        expected = set()
        for path, data in files.items():
            for node in ast.walk(ast.parse(data)):
                if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
                    expected.add((path, start, node.end_lineno, node.name))
        self.assertEqual(len(expected), 284)
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/health").json()["commit"], commit)
            for doc in exported["docs"]:
                path, start, end = doc["path"], doc["start"], doc["end"]
                expected.remove((path, start, end, doc["name"].split(".")[-1]))
                lines = files[path].decode().splitlines()[start - 1:end]
                url = f"https://github.com/psf/requests/blob/{commit}/src/requests/{path}#L{start}"
                if end != start:
                    url += f"-L{end}"
                self.assertEqual((doc["url"], doc["commit"]), (url, commit))
                self.assertEqual(exported["files"][path][start - 1:end], lines)
                self.assertEqual(client.get("/api/symbols/" + doc["id"]).json(),
                                 dict(lines=lines, url=url, commit=commit))
            self.assertFalse(expected)
            top = client.post("/api/search", json={"question": "guess_filename"}).json()["results"][0]
            self.assertTrue(top["url"].endswith("/utils.py#L261-L265"))

    def test_integrity_failure(self):
        with patch.dict(MANIFEST["blobs"], {"utils.py": "0" * 40}):
            with self.assertRaisesRegex(ValueError, "utils.py"):
                bundled_files()

    def test_local_only_citation(self):
        sha = "b" * 40
        for remote in ["", "https://other.example/user/repo", "https://user:token@github.com/a/b"]:
            src = Revision(github_slug(remote), sha)
            self.assertIsNone(src.url("local.py", 1, 2))
            self.assertEqual(src.cite("fn", "local.py", 1, 2), f"[fn | local.py:1-2 @ {sha}]")
        for remote in ["https://github.com/a/b.git", "git@github.com:a/b", "ssh://git@github.com/a/b.git"]:
            self.assertEqual(github_slug(remote), "a/b")

    def test_no_local_source_in_export(self):
        with patch("export_demo.revision", return_value=Revision(None, "a" * 40)):
            with self.assertRaisesRegex(ValueError, "restricted"):
                export_index()
