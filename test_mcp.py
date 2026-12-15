import sys
import subprocess
from tempfile import TemporaryDirectory
from importlib.util import find_spec
import unittest
from pathlib import Path

if find_spec("mcp") is None:
    raise unittest.SkipTest("Install requirements-mcp.txt to test the MCP server")

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class CodeFindProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_round_trip(self):
        path = Path(__file__).with_name("codefind_mcp.py").resolve()
        params = StdioServerParameters(command=sys.executable, args=[str(path)])
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()
            self.assertEqual({t.name for t in (await client.list_tools()).tools},
                             {"search_code", "read_symbol", "check_answer"})
            prompt = await client.get_prompt("explain_code", {"question": "What triggers HTTPError?"})
            self.assertIn("check_answer", prompt.messages[0].content.text)
            results = await client.call_tool("search_code", {"question": "raise_for_status"})
            self.assertFalse(results.isError)
            top = results.structuredContent["result"][0]
            self.assertEqual(top["name"], "Response.raise_for_status")
            source = await client.call_tool("read_symbol", {"symbol_id": top["id"]})
            self.assertIn("raise HTTPError", source.content[0].text)
            claim = dict(symbol_id=top["id"], start=1013, end=1024,
                         text="HTTP status codes from 400 to 599 trigger HTTPError here.")
            reply = await client.call_tool("check_answer", {"claims": [claim]})
            self.assertIn("models.py:1013-1024", reply.content[0].text)
            self.assertIn("/blob/0e322af87745eff34caffe4df68456ebc20d9068/src/requests/"
                          "models.py#L1013-L1024", reply.content[0].text)
            for quote, should_fail in [("raise HTTPError", False), ("return 17", True), (" ", True)]:
                checked = await client.call_tool("check_answer", {"claims": [dict(claim, quote=quote)]})
                self.assertEqual(checked.isError, should_fail)
            invalid = await client.call_tool("check_answer", {"claims": [dict(claim, start=1)]})
            self.assertTrue(invalid.isError)
            unknown = await client.call_tool("read_symbol", {"symbol_id": "../file.py:1"})
            self.assertTrue(unknown.isError)
            empty = await client.call_tool("check_answer", {"claims": []})
            self.assertIn("Insufficient evidence", empty.content[0].text)

    async def test_d18_follow_up_finds_callback_dispatcher(self):
        """Replay a two-search route to both required D18 definitions."""
        path = Path(__file__).with_name("codefind_mcp.py").resolve()
        params = StdioServerParameters(command=sys.executable, args=[str(path)])
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()

            async def find_and_read(question, name):
                results = await client.call_tool("search_code", {"question": question})
                self.assertFalse(results.isError, results.content)
                hits = {hit["name"]: hit["id"] for hit in results.structuredContent["result"]}
                self.assertIn(name, hits)
                source = await client.call_tool("read_symbol", {"symbol_id": hits[name]})
                self.assertFalse(source.isError, source.content)
                return hits[name], source.content[0].text

            question = "Where does a session run response callbacks and how can a callback replace the response?"
            session_id, session = await find_and_read(question, "Session.send")
            self.assertIn('r = dispatch_hook("response", hooks, r, **kwargs)', session)

            hook_id, hook = await find_and_read("dispatch_hook", "dispatch_hook")
            self.assertIn("if _hook_data is not None:", hook)
            self.assertIn("hook_data = _hook_data", hook)
            claims = [
                dict(symbol_id=session_id, start=710, end=710,
                     text="Session.send assigns the result of the response hooks to r."),
                dict(symbol_id=hook_id, start=29, end=33,
                     text="A non-None callback result replaces the current response."),
            ]
            reply = await client.call_tool("check_answer", {"claims": claims})
            self.assertFalse(reply.isError, reply.content)
            self.assertIn("sessions.py:710-710", reply.content[0].text)
            self.assertIn("hooks.py:29-33", reply.content[0].text)

    async def test_local_commit_ignores_workspace_and_symlinks(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)

            def git(*argv):
                return subprocess.check_output(
                    ["git", "-C", folder, "-c", "user.name=Test", "-c", "user.email=t@example.org",
                     *argv], text=True).strip()

            git("init", "-q")
            git("remote", "add", "origin", "git@github.com:example/sample.git")
            pkg = root / "lib"
            pkg.mkdir()
            file = pkg / "price #1.py"
            file.write_text("def subtotal():\n    return 10\n")
            (root / "alias.py").symlink_to(file)
            git("add", ".")
            git("commit", "-qm", "initial")
            sha = git("rev-parse", "HEAD")
            file.write_text("def subtotal():\n    return 20\n")
            git("commit", "-qam", "later")
            file.write_text("def subtotal():\n    return 30\n")
            (root / "extra.py").write_text("def subtotal(): pass")
            params = StdioServerParameters(command=sys.executable, args=[
                str(Path(__file__).with_name("codefind_mcp.py").resolve()),
                "--repo", folder, "--ref", sha])
            async with stdio_client(params) as streams, ClientSession(*streams) as client:
                await client.initialize()
                hits = await client.call_tool("search_code", {"question": "subtotal"})
                hit, = hits.structuredContent["result"]
                self.assertEqual(hit["commit"], sha)
                self.assertEqual(hit["url"],
                                 f"https://github.com/example/sample/blob/{sha}/lib/price%20%231.py#L1-L2")
                source = await client.call_tool("read_symbol", {"symbol_id": hit["id"]})
                self.assertIn("return 10", source.content[0].text)
                claim = dict(symbol_id=hit["id"], start=2, end=2, text="Returns ten.", quote="return 10")
                reply = await client.call_tool("check_answer", {"claims": [claim]})
                self.assertIn(f"/blob/{sha}/lib/price%20%231.py#L2)", reply.content[0].text)
                self.assertTrue((await client.call_tool(
                    "read_symbol", {"symbol_id": "alias.py:1"})).isError)

    @unittest.skipUnless(Path(__file__).with_name(".git").exists(), "Requires a Git checkout")
    async def test_codefind_as_second_repository(self):
        root = Path(__file__).resolve().parent
        sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        params = StdioServerParameters(command=sys.executable,
                                       args=[str(root / "codefind_mcp.py"), "--repo", str(root)])
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()
            for symbol, filename, text in [
                ("build_index", "codefind.py", "CREATE VIRTUAL TABLE"),
                ("grade", "benchmark.py", "partial"),
                ("check_answer", "codefind_mcp.py", "claim.start"),
            ]:
                hits = await client.call_tool("search_code", {"question": symbol})
                hit = next(h for h in hits.structuredContent["result"]
                           if h["name"] == symbol and h["path"] == filename)
                self.assertEqual(hit["commit"], sha)
                response = await client.call_tool("read_symbol", {"symbol_id": hit["id"]})
                self.assertIn(text, response.content[0].text)
