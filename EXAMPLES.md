# Three searches to try on Requests

These are selected **development** cases from [dev.jsonl](dev.jsonl). Paste each question into the [Requests explorer](https://codefind-requests.branchinglime128.chatgpt.site/). Look for the symbols in the first five hits. The [recorded baseline](dev-results.csv) used a single query per case.

| ID | Question | Expected definitions | Recorded outcome |
| --- | --- | --- | --- |
| D02 | Find the implementation of create_cookie. | `cookies.py` → `create_cookie` | Complete, rank 3 |
| D13 | What two conditions make a response count as a redirect? | `models.py` → `Response.is_redirect` | Complete, rank 3 |
| D18 | Where does a session run response callbacks and how can a callback replace the response? | `sessions.py` → `Session.send` and `hooks.py` → `dispatch_hook` | Partial, caller at rank 5 |

## Investigate the miss

[Open the caller](https://codefind-requests.branchinglime128.chatgpt.site/?q=Session.send) and find the assignment to `r` after the adapter sends the request. Then [look up dispatch_hook](https://codefind-requests.branchinglime128.chatgpt.site/?q=dispatch_hook). A callback returning a replacement response changes the value passed on to later callbacks.

That follow-up is a separate search. D18 keeps its partial score. See the [evaluation protocol](EVALUATION.md) for the query budget and the revision check that aligns excerpts with upstream Git blobs.
