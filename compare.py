"""Compare retrieval methods on development and optional peer questions."""
import argparse
import csv
import json
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from statistics import median
from time import perf_counter
from zipfile import ZipFile

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from benchmark import ROOT, evaluate, verify_inputs
from codefind import build_index, search


class VectorSearch:
    def __init__(self, db, backend):
        records = db.execute("SELECT path, first, last, kind, name, body FROM symbols ORDER BY rowid")
        self.locations = []
        texts = []
        for path, first, last, kind, name, body in records:
            self.locations.append((path, first, last, kind, name))
            texts.append(f"{name} {name} {body}".replace("_", " "))
        self.model = None
        if backend == "neural":
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
        else:
            self.words = TfidfVectorizer(stop_words="english", sublinear_tf=True)
            features = self.words.fit_transform(texts)
            self.projection = TruncatedSVD(n_components=96, random_state=42)
            self.projection.fit(features)
        self.matrix = self.encode(texts)

    def encode(self, texts):
        if self.model is not None:
            return self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return normalize(self.projection.transform(self.words.transform(texts)))

    def lookup(self, db, question):
        vector = self.encode([question.replace("_", " ")])[0]
        scores = self.matrix @ vector
        order = np.argsort(-scores, kind="stable")
        return [self.locations[i] for i in order[:5] if scores[i] > 0]

    def hybrid(self, db, question):
        return fuse(search(db, question), self.lookup(db, question))


def fuse(keyword, vector):
    """Reciprocal rank fusion. Equal scores retain keyword insertion order."""
    scores = Counter()
    for results in (keyword, vector):
        for rank, location in enumerate(results, 1):
            scores[location] += 1 / (10 + rank)
    return [location for location, score in scores.most_common(5)]


def measure(db, questions, methods, output):
    rows = []
    for method, retrieve in methods.items():
        report = evaluate(db, questions, retrieve)
        elapsed = []
        for row in questions:
            start = perf_counter()
            retrieve(db, row["question"])
            elapsed.append((perf_counter() - start) * 1000)
        counts = Counter(r["status"] for r in report)
        total = len(report) - counts["unscored"]
        print(f"{method}: {counts['complete']}/{total} complete, "
              f"{counts['partial']} partial, {counts['miss']} missed, "
              f"{median(elapsed):.2f} ms median")
        for row in report:
            rows.append(dict(method=method, **row))
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["lsa", "neural"], default="lsa")
    parser.add_argument("--query", help="Show five results per method for one question")
    args = parser.parse_args()
    verify_inputs()
    with tempfile.TemporaryDirectory() as folder, closing(sqlite3.connect(":memory:")) as db:
        with ZipFile(ROOT / "requests-source.zip") as source:
            source.extractall(folder)
        build_index(db, Path(folder))
        vectors = VectorSearch(db, args.backend)
        print(f"Vector matrix: {vectors.matrix.shape}, {vectors.matrix.nbytes:,} bytes")
        methods = {"bm25": search, args.backend: vectors.lookup, "hybrid": vectors.hybrid}
        if args.query:
            for name, retrieve in methods.items():
                print(name)
                for path, start, end, kind, symbol in retrieve(db, args.query):
                    print(f"  {path}:{start}-{end} {symbol}")
            return
        for source, prefix in [("dev.jsonl", "development"), ("peers.jsonl", "peer")]:
            path = ROOT / source
            if path.exists():
                questions = [json.loads(line) for line in path.read_text().splitlines()]
                print(prefix)
                measure(db, questions, methods, ROOT / f"{prefix}-{args.backend}.csv")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
