"""Score the frozen top-five retriever without tuning or sending queries externally."""
import argparse
import csv
import hashlib
import json
import platform
import sqlite3
from collections import Counter
from statistics import median
from time import perf_counter_ns
from zipfile import ZipFile

from benchmark import ROOT, evaluate, verify_inputs
from codefind import search
from snapshot import bundled_files, index_files, snapshot


def upstream_labels(questions):
    """Transfer a label only if its entire definition is unchanged line by line."""
    from copy import deepcopy
    original = bundled_files(legacy=True)
    db, files, _ = snapshot()
    rows = deepcopy(questions)
    for row in rows:
        for item in row["required"]:
            path = item["file"]
            start, end = item["start"], item["end"]
            old = original[path].decode().splitlines()[start - 1:end]
            positions = db.execute("SELECT first, last FROM symbols WHERE path=? AND name=?",
                                   (path, item["symbol"])).fetchall()
            matches = [(a, b) for a, b in positions if files[path][a - 1:b] == old]
            if len(matches) != 1:
                raise ValueError(f"Review changed or ambiguous definition in {row['id']}")
            a, b = matches[0]
            item.update(start=a, end=b, evidence=[n + a - start for n in item["evidence"]])
    return rows


def score(upstream=False):
    path = ROOT / "heldout.zip"
    if not path.exists():
        raise SystemExit("Place the original private heldout.zip next to release_eval.py.")
    verify_inputs()
    with ZipFile(path) as archive:
        questions = [json.loads(line) for line in archive.read("heldout.jsonl").splitlines()]
    if upstream:
        questions = upstream_labels(questions)
        db, _, _ = snapshot()
    else:
        db, _, _ = index_files(bundled_files(legacy=True))
    # One query per case. Only symbol locations enter the original Week 2 grader.
    report = evaluate(db, questions)
    summary = []
    for item in report:
        summary.append({
            "id": item["id"], "category": item["category"], "status": item["status"],
            "returned": len(item["hits"].split(" | ")) if item["hits"] else 0,
        })
    return db, questions, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Generate the anonymized release CSV")
    parser.add_argument("--upstream", action="store_true", help="Replay on the v1.1 source")
    args = parser.parse_args()
    db, questions, summary = score(args.upstream)
    target = ROOT / "release-results.csv"
    if args.write and args.upstream:
        parser.error("Cannot overwrite the original report with a replay")
    if args.write:
        with target.open("w", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=list(summary[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(summary)
    else:
        with target.open(newline="") as data:
            saved = list(csv.DictReader(data))
        for item in saved:
            item["returned"] = int(item["returned"])
        if saved != summary:
            raise SystemExit("Release results differ from the recorded run.")
    for category in ("exact", "behavior", "flow", "unknown"):
        group = [item for item in summary if item["category"] == category]
        print(category, dict(Counter(row["status"] for row in group)))
    # Timing repetitions only. They do not increase the evaluation sample size.
    elapsed = []
    for _ in range(25):
        for row in questions:
            start = perf_counter_ns()
            search(db, row["question"])
            elapsed.append((perf_counter_ns() - start) / 1e6)
    print(f"Python {platform.python_version()}, SQLite {sqlite3.sqlite_version}, {platform.machine()}")
    print(f"{len(elapsed)} warm lookups, median {median(elapsed):.3f} ms")
    print("Report SHA-256", hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
