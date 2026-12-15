# CodeFind

Find Python definitions with file and line references. This project compares keyword search, dense vectors and reciprocal rank fusion on a fixed snapshot of Requests 2.32.3. The read-only MCP server provides source evidence to a connected AI assistant and checks the line ranges in its proposed answer.

## Reproduce the comparison

Use Python 3.11 or 3.12 with SQLite FTS5. From the project folder on Linux run

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m unittest -v
    python compare.py
    python compare.py --query "Where is the timeout accepted and where is it passed onward?"

The source archive contains 18 Python files plus licensing information. The program parses the files without importing them. It builds a fresh temporary index of 284 definitions, then fits a vector model using only those definitions. Week 1 CLI commands and the original benchmark are still available via codefind.py and benchmark.py. See WEEK2.md for historical notes. The original classmate template was superseded by an optional private pilot. A public checkout can run the development suite without any private files.

## Development results

Complete means every required definition appears in the first five hits, with matching path, name and line range. Six unanswerable questions are recorded separately and excluded from this score. See development-lsa.csv for all rankings.

| Method | Complete | Partial | Miss |
|---|---:|---:|---:|
| SQLite FTS5 BM25 | 22/24 | 2 | 0 |
| LSA | 18/24 | 4 | 2 |
| Hybrid | 21/24 | 2 | 1 |

BM25 remains the default. D16 needs an intermediate call that forwards keyword arguments. D18 needs a callback dispatcher. Fusion lost the one correct D18 result BM25 had and dropped required evidence on D19. The sample is small and development-only. No generalization claim follows from these numbers.

* BM25 weights symbol names five times as heavily as bodies.
* Latent semantic analysis (LSA) projects TF-IDF features to 96 dimensions with truncated SVD and a fixed seed. Normalized vectors are ranked by cosine similarity. On a small corpus this can miss unfamiliar vocabulary. The vector matrix alone takes 218,112 bytes.
* Hybrid combines the top five from each list. A definition gets 1/(10 + rank) for each list it appears in. Keyword order breaks equal scores. With only five candidates per method, fusion cannot recover a definition absent from both.
* Timing is the median of a second pass over all queries per split in memory, including query encoding and excluding index construction. Latency depends on hardware. The two peer questions are a separate exploratory sample.

## Optional pretrained embeddings

    python -m pip install -r requirements-neural.txt
    python compare.py --backend neural

The first run downloads all-MiniLM-L6-v2. The model runs on CPU and may truncate long definitions. This uses a separate output file, development-neural.csv. Record the model revision and installed packages alongside any published results. The development results below come from the CPU run with sentence-transformers 5.7.0 and torch 2.15.0. The model revision was not recorded.

## Private data and Git

Keep the downloaded full ZIP private. Initialize Git inside the extracted folder. The ignore rules exclude heldout.zip, peers.jsonl, peer reports and the virtual environment. Keep reserved data outside any public repo, including issue attachments. The checksum file allows a checkout without heldout.zip. If supplied, it must match. Tests validate reserved structure locally without scoring it. Freeze the final configuration before evaluating reserved cases.

Before pushing, check git status and git ls-files. Use a new private GitHub repo first. Publish after reviewing files and documentation.

| Method | Exact | Behavior | Cross-file | Complete | Median retrieval |
|---|---:|---:|---:|---:|---:|
| BM25 | 6/6 | 9/9 | 7/9 | 22/24 | 0.19 ms |
| MiniLM | 5/6 | 5/9 | 3/9 | 13/24 | 5.22 ms |
| BM25 + MiniLM | 6/6 | 7/9 | 6/9 | 19/24 | 5.60 ms |

The neural hybrid lost D08, D14 and D19 relative to BM25. It also missed both D18 definitions. All three methods recovered partial evidence on each of two separate peer questions. These results motivate follow-up symbol searches. Follow-up retrieval must be evaluated separately from single-query top-five scores.

## Week 4 • CodeFind MCP server

Run the following from the project root with the existing virtual environment active.

    python -m pip install -r requirements-mcp.txt
    python -m unittest -v
    realpath .venv/bin/python --no-symlinks
    realpath codefind_mcp.py

For a local stdio MCP server in your editor, name it codefind. Use the first printed absolute path as the command and the second as its only argument. The Python path must point inside the virtual environment. For VS Code Copilot use Chat: Open Customizations, then MCP Servers and Add Server. Other clients may have a different setup screen. Restart the server if you change the snapshot.

The server indexes only the bundled Requests snapshot. It never indexes the evaluation files or your personal workspace. The editor's connected language model writes the answer. CodeFind has no separate model API key. The server checks definition IDs and line bounds. The model or a reviewer must verify that the cited code supports each claim.

Try the explain_code prompt if your client supports MCP prompts. Otherwise paste this into agent chat.

> Use CodeFind only. Call search_code for raise_for_status, then read_symbol. Which status codes trigger HTTPError? Call check_answer with a list of claims containing text, symbol_id, start and end. If the source is insufficient, pass an empty list. Return the rendered answer.

Expected evidence is models.py lines 1013–1024. Check that your editor actually invoked the tools. For cross-file testing ask how a response callback can replace the response. Look for sessions.py line 710 and hooks.py lines 25–33. For an abstention test ask for yesterday's production latency. Record whether the model declines without guessing. The protocol test uses a scripted client, so these three model checks remain separate.

### Week 4 manual checks in Codex

The local VS Code session discovered all three tools. The two factual answers matched the bundled Requests source. The latency question received the expected insufficient-evidence response.

| Case | Observed result |
|---|---|
| HTTP errors | Response.raise_for_status raises HTTPError for 400–599 (models.py lines 1013–1024). |
| Response callbacks (D18) | The answer cited Session.send (sessions.py lines 702–723) and dispatch_hook (hooks.py lines 29–33). A callback returning None preserves the current response. |
| Median latency of the last ten requests | The assistant declined to infer runtime data from source. |

These are three development examples. The pasted answers establish correctness of the outputs. They do not establish the exact sequence of tool calls. The scripted D18 test separately exercises one reproducible route from Session.send to dispatch_hook over stdio. The single-search BM25 score stays at 22/24. Run the regression with the MCP dependencies installed.

    python -m unittest -v test_mcp.CodeFindProtocolTests.test_d18_follow_up_finds_callback_dispatcher
