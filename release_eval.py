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
from snapshot import snapshot


def score():
    path = ROOT / "heldout.zip"
    if not path.exists():
        raise SystemExit("Place the original private heldout.zip next to release_eval.py.")
    verify_inputs()
    with ZipFile(path) as archive:
        questions = [json.loads(line) for line in archive.read("heldout.jsonl").splitlines()]
    db, _, _ = snapshot()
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
    args = parser.parse_args()
    db, questions, summary = score()
    target = ROOT / "release-results.csv"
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
