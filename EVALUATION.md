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

## v1.1 revision audit

The original distribution archive and scores above remain unchanged. The v1.1 serving index uses [Requests commit 0e322af](https://github.com/psf/requests/tree/0e322af87745eff34caffe4df68456ebc20d9068/src/requests). Seventeen bundled Python files already matched upstream. The distribution had patched `get_netrc_auth` in `utils.py`, shifting 38 later definitions by six lines. The build restores upstream bytes for this file and checks every Git blob ID against the [manifest](upstream/manifest.json). The corrected [guess_filename](https://github.com/psf/requests/blob/0e322af87745eff34caffe4df68456ebc20d9068/src/requests/utils.py#L261-L265) starts on line 261.

- `python -m unittest -v` checks all 284 definitions against Python AST boundaries, source text, the exported browser data, API responses and expected URLs. It checks revision selection with edited and untracked files and a symlink. It also starts MCP on CodeFind's own Git checkout and reads three definitions across three files.
- `python check_demo.py` compares 35 browser result lists with SQLite, including commit URLs.
- With the original private archive present, run `python release_eval.py` for v1 and `python release_eval.py --upstream` for v1.1. The replay transfers a label only when a unique definition has the same path, qualified name and full source lines. Its evidence offsets move with that definition. Any mismatch requires review.
- The replay matched all 20 historical outcomes, including 12/16 complete. The same questions were reused, so this is a regression check. The 20 browser, HTTP and MCP result lists also agreed in a separate local verification. No new model accuracy claim follows from this replay.

### Review of prior Codex answers

A source review by the assistant found support for the following statements in two previously captured Codex answers. These examples were selected during development. They have no independent human grading.

| Statement | Source evidence | Review |
|---|---|---|
| HTTP status codes 400 through 599 trigger HTTPError when raise_for_status runs | [models.py 1013–1024](https://github.com/psf/requests/blob/0e322af87745eff34caffe4df68456ebc20d9068/src/requests/models.py#L1013-L1024) checks both ranges and raises | Supported |
| Session callbacks run after sending and timing, before cookies and redirects | [sessions.py 702–723](https://github.com/psf/requests/blob/0e322af87745eff34caffe4df68456ebc20d9068/src/requests/sessions.py#L702-L723) assigns the hook result back to r | Supported |
| Returning None preserves the current response and a non-None value replaces it | [hooks.py 29–33](https://github.com/psf/requests/blob/0e322af87745eff34caffe4df68456ebc20d9068/src/requests/hooks.py#L29-L33) conditionally assigns hook_data | Supported |

A deliberately false claim that the dispatcher always returns 17 can cite valid lines. The new quotation check rejects a fabricated `return 17` quote. A genuine quote can still accompany a false explanation. A third captured response declined to answer a runtime question. A representative end-to-end study would need more questions, logged model versions and independent grading.

### Additional repository trial

A separate, local Git fixture used eight source files from [Click 8.1.8](https://github.com/pallets/click/tree/934813e4d421071a1b3db3973c02fe2721359a6e/src/click). The blob IDs for core, decorators, types, exceptions, termui, utils, parser and testing matched the upstream files. The fixture has its own commit. CodeFind indexed 407 definitions and returned 20 excerpts matching that checkout. No Click code is included in the hosted demo.

| Query | Expected symbol | Rank |
|---|---|---:|
| CliRunner.invoke | CliRunner.invoke | 2 |
| Where does Click prompt for a password with hidden input? | password_option | 1 |
| How are options added to a command by a decorator? | option | Outside top five |
| Where is a file opened for reading or writing? | open_file | 4 |

These four exploratory queries exercise a subset of the package. Their ranks can change with the full tree. Keep them separate from the Requests benchmark and from human usability results.
