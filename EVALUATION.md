# CodeFind retrieval evaluation

## Protocol

The release used the [Week 5 implementation](https://github.com/codemage05/codefind/tree/3a5d05ca926d26c2581ce317789ad7d4e8a6f9ea). The original checksums matched the retriever, Requests source, development set and held-out archive. Retrieval settings were frozen before scoring. The retriever received the question alone, once per scored case, without query rewriting, labels or follow-up calls.

One result counts as a match if its qualified symbol, path and inclusive definition boundaries match a label. A question is complete only when its first five hits cover every required definition. A partial result covers some required definitions. A miss covers none. Unanswerable questions have no target code.

The 50 assistant-authored questions were split into 30 development and 20 reserved cases. Required definitions do not overlap across splits. Both splits cover the same library. Two independently contributed peer questions form a separate exploratory pilot. This is a small, single-repository evaluation with no independent human grading of the labels. The scores describe retrieval coverage, not the factual accuracy of generated answers.

## Frozen BM25 results

| Category | Complete | Partial | Miss | Unscored |
|---|---:|---:|---:|---:|
| Exact lookup | 4 | 0 | 0 | 0 |
| Behavior | 4 | 0 | 2 | 0 |
| Cross-file | 4 | 2 | 0 | 0 |
| Outside snapshot | 0 | 0 | 0 | 4 |
| Total | 12 | 2 | 2 | 4 |

**12/16 (75%)** contained all required evidence. One question changes this percentage by 6.25 points. All four out-of-scope questions returned five keyword hits each. Finding code alone is a poor basis for deciding whether an answer is supported. No held-out model abstention score was measured.

The median warm SQLite search took **0.211 ms** across 25 passes over 20 queries (500 timed lookups, Python 3.12.16, SQLite 3.55.0, AMD EPYC 9V74). This excludes index construction, HTTP and model generation. Extra timing runs add no independent examples.

The release audit compared symbol order through SQLite, FastAPI, MCP and the browser ranking function on all 20 cases. All agreed. All 100 HTTP source responses matched their line ranges in the archive. These are consistency checks, separate from relevance.

## Where retrieval failed

- **H05 and H09** missed behavioral targets. The expected implementation used a method name or serialization hook that the question described in ordinary language. Other definitions with similar vocabulary occupied the five slots.
- **H13 and H15** found the correct caller at rank one and omitted its helper. Following a call is a plausible recovery strategy. It needs a fresh evaluation with a separate retrieval budget.

The [release CSV](release-results.csv) includes IDs and outcomes only. The original held-out archive is kept out of Git. With the original private heldout.zip placed in the repository root, run `python release_eval.py` to verify the archived scores and remeasure latency. The script rejects mismatched inputs. Future retriever changes should use a fresh reserved split.

## Choosing the retriever

| Development method | Complete | Partial | Miss |
|---|---:|---:|---:|
| BM25 | 22/24 | 2 | 0 |
| BM25 + LSA | 21/24 | 2 | 1 |
| BM25 + MiniLM | 19/24 | 3 | 2 |
| LSA | 18/24 | 4 | 2 |
| MiniLM | 13/24 | 5 | 6 |

Six out-of-scope development cases are unscored. Inspect the [LSA run](development-lsa.csv), [neural run](development-neural.csv), [baseline](dev-results.csv) and [labels](dev.jsonl). The neural CPU run used sentence-transformers 5.7.0 and torch 2.15.0. The model revision was not recorded. All methods recovered partial evidence for both peer questions.

BM25 weights names five times as heavily as bodies. Latent semantic analysis projects TF-IDF features to 96 dimensions. MiniLM encodes 384 dimensions and may truncate long definitions. Hybrid search fuses the top five from each method using 1/(10 + rank). It cannot recover a definition missing from both lists. The neural hybrid lost D08, D14 and D19 relative to keyword search. BM25 gave the highest development coverage and lowest median latency in the neural comparison (0.19 ms versus 5.22 ms for MiniLM and 5.60 ms for hybrid).

## Manual integration checks

The VS Code run discovered all three tools and returned correct cited answers on two development questions. The response about HTTP errors identified 400–599. The callback answer cited both Session.send and dispatch_hook. The assistant declined a runtime-latency question. These outputs verify three examples. The exact model tool-call trace was unavailable.

D18 originally retrieved Session.send at rank five and missed dispatch_hook. A separate scripted MCP test demonstrates a two-search recovery and checks both source locations. Run `python -m unittest -v test_mcp.CodeFindProtocolTests.test_d18_follow_up_finds_callback_dispatcher`. The original single-search score stays fixed.
