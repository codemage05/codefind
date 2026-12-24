# CodeFind

Search Python source by name or behavior, inspect the exact lines and follow calls between files. The MCP server indexes a local Python Git repository at a selected commit. The [public demo](https://codefind-requests.branchinglime128.chatgpt.site) and FastAPI example use **284 definitions in 18 files** from [Requests 2.32.3](https://github.com/psf/requests/tree/0e322af87745eff34caffe4df68456ebc20d9068/src/requests).

**[Connect a local repository](#connect-an-mcp-client) · [Evaluation report](EVALUATION.md) · [Per-question results](release-results.csv)**

> **Where can a callback replace the response?**
> `Session.send` assigns the result of the response hooks back to the response variable at [sessions.py line 710](https://github.com/psf/requests/blob/0e322af87745eff34caffe4df68456ebc20d9068/src/requests/sessions.py#L710). The dispatcher passes each non-None return value to the next callback at [hooks.py lines 29–33](https://github.com/psf/requests/blob/0e322af87745eff34caffe4df68456ebc20d9068/src/requests/hooks.py#L29-L33). A callback returning None leaves the current response in place.

[Find the caller](https://codefind-requests.branchinglime128.chatgpt.site/?q=Session.send) and [inspect the dispatcher](https://codefind-requests.branchinglime128.chatgpt.site/?q=dispatch_hook). Each search returns up to five definitions. The web explorer lets you inspect and copy the evidence. An MCP client can use the same evidence to generate a cited explanation.

## Results

**Why BM25?** On the 24 answerable development questions, BM25 returned every required definition in the first five results for 22 questions. Combining BM25 with MiniLM covered 19, and MiniLM alone covered 13. I kept the simpler keyword search for the release. [Compare the methods](EVALUATION.md#choosing-the-retriever).

[Try three public examples](EXAMPLES.md) or rerun the [development questions](dev.jsonl) with `python compare.py` after setup. The held-out archive is private. The [release CSV](release-results.csv) lists outcomes by question ID, so a public checkout can reproduce the development evaluation only.

The frozen BM25 retriever found **all required definitions in the top five for 12 of 16 answerable held-out questions (75%)**. Two had partial evidence and two missed. Four further questions required external information. These scores measure single-query retrieval on one package. The development score was 22/24. The v1.1 replay on verified upstream source preserved all per-question outcomes. See the [revision audit](EVALUATION.md#v11-revision-audit) for the source correction and checks on other repositories.

| Held-out task | Complete | Partial | Missed |
|---|---:|---:|---:|
| Exact symbol | 4/4 | 0 | 0 |
| Plain-English behavior | 4/6 | 0 | 2 |
| Cross-file flow | 4/6 | 2 | 0 |

## Run locally

Use Python 3.12 with SQLite FTS5. From the repository root on Linux run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-web.txt
python -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [the web app](http://127.0.0.1:8000) or [API documentation](http://127.0.0.1:8000/docs). To run in Docker, use `docker build -t codefind:local .` followed by `docker run --rm -p 127.0.0.1:8000:8000 codefind:local`. The image runs as a non-root user, honors PORT and requires a writable temporary directory while indexing.

```bash
curl http://127.0.0.1:8000/api/health
curl -X POST http://127.0.0.1:8000/api/search -H 'Content-Type: application/json' -d '{"question":"dispatch_hook"}'
curl http://127.0.0.1:8000/api/symbols/hooks.py:22
```

Search accepts up to 300 characters. Empty or punctuation-only queries return 422. A valid query with no matches returns an empty list. Unknown symbol IDs return 404. The API logs route patterns, response codes, timings and hit counts. The web interface puts the query in the browser URL.

## Architecture

```mermaid
flowchart TD
    A[Requests archive and upstream correction] --> B[Verify Git blobs and parse AST]
    H1[Local Git commit] --> H2[Read tracked Python blobs]
    H2 --> H3[Private in-memory index]
    H3 --> E
    B --> C[SQLite FTS5 and source lines]
    C --> D[FastAPI]
    C --> E[MCP server]
    C --> F[Export term frequencies]
    D --> G[Local web interface]
    E --> H[Editor assistant]
    F --> I[Browser demo]
```

The service and MCP server share the same index builder and retrieval function. The bundled snapshot checks the archive hash, restores upstream `utils.py` and verifies all 18 Git blob IDs against [the manifest](upstream/manifest.json) before parsing. Local MCP mode reads a separate Git tree at startup. The browser demo ships the licensed source and precomputed term frequencies. It ranks queries locally, so opening the demo needs no server key. Its tokenizer may differ from SQLite for unusual Unicode. The hosted demo exposes the bundled Requests snapshot only.

The CLI can also index a local Python folder. Try `python codefind.py index .` and `python codefind.py search "build_index"`. Re-index after editing source files. The CLI database contains local code and stays outside Git.

## Connect an MCP client

Install `python -m pip install -r requirements-mcp.txt`. Obtain the absolute interpreter and script paths using `realpath --no-symlinks .venv/bin/python` and `realpath codefind_mcp.py`. In Codex, substitute those paths in this TOML entry in your local configuration.

```toml
[mcp_servers.codefind]
command = "/absolute/path/to/.venv/bin/python"
args = ["/absolute/path/to/codefind_mcp.py", "--repo", "/absolute/path/to/python-repo", "--ref", "HEAD"]
```

Use a trusted repository root and install Git. Omit both flags to use bundled Requests. With `--repo` alone the server resolves HEAD once. Use a tag or full SHA with `--ref` to reproduce a specific revision. Restart the MCP server to change revisions. Untracked files, working edits, symlinks, submodules and hidden directories are excluded. The local loader accepts up to 10,000 Python files and 64 MiB of Python source. Use a client authorized to read this code. The client may send retrieved excerpts to its model provider.

For a quick test, point `--repo` at this checkout and ask Codex

> Use only CodeFind to show how build_index creates the search table. Read the definition, quote the supporting line and return the checked citation.

1. `search_code` returns up to five definitions with their resolved commit and available GitHub links.
2. `read_symbol` returns numbered lines. Search again for missing helpers.
3. `check_answer` checks IDs and line bounds. When supplied, a quote must occur in that span. The model or reviewer must still judge meaning. An empty list signals insufficient evidence.

For GitHub origins, publish the selected commit to that remote before sharing links. Remote reachability and reader permissions are not checked. Other repositories get a full SHA and local path. Use `git show <sha>:<path>` in the checkout to inspect the cited version.

The browser stays scoped to public Requests. Choose **GitHub** to open the displayed range, or **Copy citation** to get a Markdown link. The [contributor trial instructions](USER_TRIAL.md) describe two tasks for new users.

## Verify and reproduce

```bash
python -m pip install -r requirements.txt -r requirements-web.txt -r requirements-mcp.txt httpx
python -m unittest -v
python check_demo.py
python compare.py
```

The browser check needs Node.js 20+. For the optional CPU neural comparison, install `requirements-neural.txt` then run `python compare.py --backend neural`. The first run downloads all-MiniLM-L6-v2. See [evaluation](EVALUATION.md) for data access, raw results and caveats.

GitHub Actions tests the CLI, MCP, API, retrieval regressions and browser rankings, then builds Docker and exercises the homepage, health and search routes. Successful pushes package the image and browser build for seven days. Demo publication is separate. The third-party license and attribution are in [web/license.txt](web/license.txt).
