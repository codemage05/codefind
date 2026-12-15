"""Run Week 1 keyword search against the development set only."""
import csv
import hashlib
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile

from codefind import build_index, search

ROOT = Path(__file__).resolve().parent


def verify_inputs():
    hashes = json.loads((ROOT / "checksums.json").read_text())
    for name, expected in hashes.items():
        if name == "heldout.zip" and not (ROOT / name).exists():
            continue
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"{name} changed. Restore the original Week 2 files for this baseline.")


def grade(row, results):
    found = {(path, start, end, name): rank
             for rank, (path, start, end, kind, name) in enumerate(results, 1)}
    ranks = []
    for item in row["required"]:
        key = (item["file"], item["start"], item["end"], item["symbol"])
        ranks.append(found.get(key))
    if not ranks:
        return "unscored", ranks
    if all(ranks):
        return "complete", ranks
    return ("partial" if any(ranks) else "miss"), ranks


def evaluate(db, questions, retrieve=search):
    report = []
    for row in questions:
        for item in row["required"]:
            key = (item["file"], item["start"], item["end"], item["symbol"])
            exists = db.execute(
                "SELECT 1 FROM symbols WHERE path=? AND first=? AND last=? AND name=?", key
            ).fetchone()
            first, last = item["evidence"]
            if not exists or not item["start"] <= first <= last <= item["end"]:
                raise ValueError(f"Invalid evidence for {row['id']}")
        # Only the user's question reaches the search function.
        results = retrieve(db, row["question"])
        status, ranks = grade(row, results)
        expected = []
        for item, rank in zip(row["required"], ranks):
            start, end = item["evidence"]
            expected.append(f"{item['symbol']} ({item['file']}:{start}-{end}) rank {rank or 'missing'}")
        hits = [f"{name} ({path}:{first}-{last})" for path, first, last, _, name in results]
        report.append(dict(id=row["id"], category=row["category"], question=row["question"],
                           status=status, evidence=" | ".join(expected), hits=" | ".join(hits)))
    return report


def main():
    verify_inputs()
    questions = [json.loads(line) for line in (ROOT / "dev.jsonl").read_text().splitlines()]
    with tempfile.TemporaryDirectory() as folder, closing(sqlite3.connect(":memory:")) as db:
        with ZipFile(ROOT / "requests-source.zip") as source:
            source.extractall(folder)
        build_index(db, Path(folder))
        report = evaluate(db, questions)

    for category in ("exact", "behavior", "flow", "unknown", "answerable"):
        group = [r for r in report if r["category"] == category]
        if category == "answerable":
            group = [r for r in report if r["category"] != "unknown"]
        if category == "unknown":
            print(f"unknown: {len(group)} unscored, {sum(bool(r['hits']) for r in group)} returned hits")
        else:
            complete = sum(r["status"] == "complete" for r in group)
            partial = sum(r["status"] == "partial" for r in group)
            print(f"{category}: {complete}/{len(group)} complete, {partial} partial")
    with (ROOT / "dev-results.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(report[0]))
        writer.writeheader()
        writer.writerows(report)
    print("Saved dev-results.csv")


if __name__ == "__main__":
    main()
