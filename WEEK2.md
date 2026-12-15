# CodeFind • Week 2 retrieval benchmark

Open the extracted codefind-week2 folder in VS Code. Run in that folder with Python 3.10+ and SQLite FTS5. No pip install, network connection or API key is needed.

    python3 benchmark.py
    python3 -m unittest -v

The first command rebuilds a temporary index and writes dev-results.csv. Open that file in a spreadsheet. The second checks the original CLI and the benchmark, including held-out label structure without running held-out searches.

## Read your first miss

Find D16 in the CSV. The evidence column lists each required definition with the lines that explain its role and where it ranked. The hits column lists the actual five results in order. To inspect the exact source, run

    python3 -m zipfile -e requests-source.zip source
    python3 codefind.py index source
    python3 codefind.py search "Where is the timeout accepted and where is it passed onward?"

Open source/sessions.py and press Ctrl+G, then enter 703. The session passes **kwargs into the adapter. The word timeout is absent on that forwarding line. In D18 the user's word “callbacks” differs from the helper name dispatch_hook. These are hypotheses to test in Week 3.

## Data and scoring

| Category | Development | Held out |
|---|---:|---:|
| Exact definition | 6 | 4 |
| Plain-language behavior | 9 | 6 |
| Cross-file flow | 9 | 6 |
| Outside the snapshot | 6 | 4 |

Each line of dev.jsonl is one JSON object. Every required item records the relative file, qualified symbol, full indexed definition range and a smaller supporting line range, inclusive and one-based. Lookup questions use the declaration. All listed definitions are required. A parent class hit cannot substitute for a method. The score counts questions with every required definition among five results. Partial credit is reported separately. Questions about runtime data, external systems or history have no source evidence. We log their hits and defer abstention scoring until an answer generator exists.

Week 1 BM25 found full evidence on 6/6 exact, 9/9 behavior and 7/9 flow questions. Overall 22/24 complete and 2 partial. Five of six unknowns yielded keyword hits. This measures retrieval coverage on a small, assistant-authored development set. Three questions (D07, D08, D16) were explored in Week 1. It measures neither answer correctness nor generalization to new repositories. No independent human review yet.

The frozen corpus is the local system distribution of Requests 2.32.3, 18 Python files, 284 definitions. The source archive includes its license and copyright notice. The archive hash in checksums.json pins these exact bytes, as downstream distributions can differ from upstream releases. The benchmark parses the files without importing them.

## Keep the evaluation fair

The 20 reserved cases are in heldout.zip, excluded from scoring. This is a convenience boundary, not encryption. Keep that archive private during tuning. Tests check for duplicate questions and shared required definitions between splits. Different questions may still concern the same feature. Keep this baseline intact and implement new retrieval methods separately. Freeze retrieval settings and prompts before evaluating the reserved cases in Week 6.

## Collect two independent questions

Send the following separately to two classmates before showing them examples or results.

> I'm testing a code search tool on the Python Requests library. Imagine you're trying to understand how it works. Could you send me one question in your own words that you'd actually ask while coding? Please skip file names and answers. May I include your question anonymously in my project?

Record each response verbatim with permission in classmates.csv. Use anonymous IDs. Check that each is in scope and distinct from existing development questions. Verify the supporting source lines before scoring. Keep these as an extra pilot, or replace two assistant questions in the same development categories in a new dataset version and rerun the baseline. Preserve the original scores and held-out split. Avoid claiming peer contributions until received.
