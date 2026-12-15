# CodeFind

Find Python definitions with file and line references. This project compares keyword search, dense vectors and reciprocal rank fusion on a fixed snapshot of Requests 2.32.3. It currently returns code locations. Answer generation and MCP integration are planned.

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

The first run downloads all-MiniLM-L6-v2. The model runs on CPU and may truncate long definitions. This uses a separate output file, development-neural.csv. Record the model revision and installed packages alongside any published results. No MiniLM scores are claimed here.

## Private data and Git

Keep the downloaded full ZIP private. Initialize Git inside the extracted folder. The ignore rules exclude heldout.zip, peers.jsonl, peer reports and the virtual environment. Keep reserved data outside any public repo, including issue attachments. The checksum file allows a checkout without heldout.zip. If supplied, it must match. Tests validate reserved structure locally without scoring it. Freeze the final configuration before evaluating reserved cases.

Before pushing, check git status and git ls-files. Use a new private GitHub repo first. Publish after reviewing files and documentation.
