"""Build an independent browser demo from the pinned SQLite corpus."""
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

from codefind import STOP
from snapshot import ROOT, REQUESTS, revision, snapshot


def export_index():
    db, files, _ = snapshot()
    if revision() != REQUESTS:
        raise ValueError("Export is restricted to the verified Requests snapshot")
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS vocab USING fts5vocab(symbols, instance)")
    docs = []
    positions = {}
    rows = db.execute("SELECT rowid, path, first, last, name, kind FROM symbols ORDER BY path, first, name")
    for rowid, path, first, last, name, kind in rows:
        positions[rowid] = len(docs)
        docs.append(dict(id=f"{path}:{first}", path=path, start=first, end=last, name=name, kind=kind,
                         commit=REQUESTS.commit, url=REQUESTS.url(path, first, last)))
    lengths = [0] * len(docs)
    postings = defaultdict(list)
    for term, rowid, frequency, count in db.execute("""
        SELECT term, doc, SUM(CASE col WHEN 'name' THEN 5 ELSE 1 END), COUNT(*)
        FROM vocab GROUP BY term, doc
    """):
        pos = positions[rowid]
        lengths[pos] += count
        postings[term].append([pos, frequency])
    return dict(docs=docs, files=files, lengths=lengths, average=sum(lengths) / len(docs),
                stop=sorted(STOP), postings=postings)


def export(destination):
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "app.js", "style.css", "license.txt"):
        shutil.copyfile(ROOT / "web" / name, destination / name)
    shutil.copyfile(ROOT / "browser/client.mjs", destination / "client.js")
    (destination / "index.json").write_text(json.dumps(export_index(), separators=(",", ":")))


if __name__ == "__main__":
    export(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist")
