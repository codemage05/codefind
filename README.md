# CodeFind

Search Python source by name or behavior, inspect the exact lines and follow calls between files. CodeFind indexes **284 definitions in 18 files** from Requests 2.32.3.

**[Try the live explorer](https://codefind-requests.branchinglime128.chatgpt.site) · [Evaluation report](EVALUATION.md) · [Per-question results](release-results.csv)**

> **Where can a callback replace the response?**
> `Session.send` assigns the result of the response hooks back to the response variable at `sessions.py:710`. The dispatcher passes each non-None return value to the next callback at `hooks.py:29–33`. A callback returning None leaves the current response in place.

[Find the caller](https://codefind-requests.branchinglime128.chatgpt.site/?q=Session.send) and [inspect the dispatcher](https://codefind-requests.branchinglime128.chatgpt.site/?q=dispatch_hook). Each search returns up to five definitions. The web explorer lets you inspect and copy the evidence. An MCP client can use the same evidence to generate a cited explanation.

## Results

The frozen BM25 retriever found **all required definitions in the top five for 12 of 16 answerable held-out questions (75%)**. Two had partial evidence and two missed. Four further questions required external information. These scores measure single-query retrieval on one package. The development score was 22/24.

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
    A[Requests source archive] --> B[Verify checksum and parse AST]
    B --> C[SQLite FTS5 and source lines]
    C --> D[FastAPI]
    C --> E[MCP server]
    C --> F[Export term frequencies]
    D --> G[Local web interface]
    E --> H[Editor assistant]
    F --> I[Browser demo]
```

The Python service and MCP server use the same index builder and retrieval function. They load a read-only snapshot once per serving thread. The browser demo ships the licensed source and precomputed term frequencies. It ranks queries locally, so opening the demo needs no server key. Its tokenizer may differ from SQLite for unusual Unicode. The hosted demo exposes the bundled Requests snapshot only.

The CLI can also index a local Python folder. Try `python codefind.py index .` and `python codefind.py search "build_index"`. Re-index after editing source files. The CLI database contains local code and stays outside Git.

## Connect an MCP client

Install `python -m pip install -r requirements-mcp.txt`. Obtain the absolute interpreter and script paths using `realpath --no-symlinks .venv/bin/python` and `realpath codefind_mcp.py`. In Codex, substitute those paths in this TOML entry in your local configuration.

```toml
[mcp_servers.codefind]
command = "/absolute/path/to/.venv/bin/python"
args = ["/absolute/path/to/codefind_mcp.py"]
```

Ask the connected model to use `search_code`, inspect candidates via `read_symbol`, search for missing helpers and pass each claim with its symbol ID and line range to `check_answer`. An empty list renders an insufficient-evidence response. The server validates IDs and line boundaries. A person or model still has to check whether the lines support the claim.

## Verify and reproduce

```bash
python -m pip install -r requirements.txt -r requirements-web.txt -r requirements-mcp.txt httpx
python -m unittest -v
python check_demo.py
python compare.py
```

The browser check needs Node.js 20+. For the optional CPU neural comparison, install `requirements-neural.txt` then run `python compare.py --backend neural`. The first run downloads all-MiniLM-L6-v2. See [evaluation](EVALUATION.md) for data access, raw results and caveats.

GitHub Actions tests the CLI, MCP, API, retrieval regressions and browser rankings, then builds Docker and exercises the homepage, health and search routes. Successful pushes package the image and browser build for seven days. Demo publication is separate. The third-party license and attribution are in [web/license.txt](web/license.txt).
