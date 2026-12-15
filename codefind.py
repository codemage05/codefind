"""Index a Python source tree and search its definitions offline."""
import argparse
import ast
import os
from pathlib import Path
import re
import sqlite3
import sys
import tokenize
from contextlib import closing

SKIP = {"venv", "env", "__pycache__", "node_modules", "build", "dist"}
STOP = set("a an the is are where when how what which does do i to for of in and".split())


def definitions(node, lines, prefix=""):
    """Walk scopes so that methods and nested functions keep their parent names."""
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            yield from definitions(child, lines, prefix)
            continue

        name = prefix + child.name
        start = min([child.lineno] + [d.lineno for d in child.decorator_list])
        end = child.end_lineno
        if isinstance(child, ast.ClassDef):
            kind = "class"
            # Avoid matching the whole class whenever one method matches.
            body = ast.get_docstring(child) or ""
        else:
            kind = "method" if isinstance(node, ast.ClassDef) else "function"
            body = "".join(lines[start - 1:end])
        yield name, body, kind, start, end
        yield from definitions(child, lines, name + ".")


def build_index(db, root):
    if not root.is_dir():
        raise ValueError(f"Directory does not exist: {root}")
    db.execute("BEGIN IMMEDIATE")
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master")}
    if tables and "codefind_project" not in tables:
        raise ValueError("Choose an empty database or an existing Codefind index.")
    db.execute("CREATE TABLE IF NOT EXISTS codefind_project(root TEXT)")
    db.execute("DELETE FROM codefind_project")
    db.execute("INSERT INTO codefind_project VALUES (?)", (str(root),))
    db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS symbols USING fts5(
        name, body, kind UNINDEXED, path UNINDEXED, first UNINDEXED, last UNINDEXED
    )""")
    db.execute("DELETE FROM symbols")
    files = skipped = 0
    for directory, folders, filenames in os.walk(root, onerror=raise_error):
        folders[:] = sorted(d for d in folders if d not in SKIP and not d.startswith("."))
        for filename in sorted(filenames):
            path = Path(directory) / filename
            if path.suffix != ".py" or path.is_symlink() or not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            try:
                with tokenize.open(path) as source:
                    text = source.read()
                tree = ast.parse(text, filename=relative)
                rows = list(definitions(tree, text.splitlines(keepends=True)))
            except (SyntaxError, UnicodeError, OSError, RecursionError) as error:
                print(f"Skipping {relative}: {error}", file=sys.stderr)
                skipped += 1
                continue
            db.executemany("INSERT INTO symbols VALUES (?, ?, ?, ?, ?, ?)",
                           ((name, body, kind, relative, start, end)
                            for name, body, kind, start, end in rows))
            files += 1
    count = db.execute("SELECT count(*) FROM symbols").fetchone()[0]
    if not count:
        raise ValueError("No definitions found. Check the source folder.")
    db.commit()
    print(f"Indexed {count} definitions in {files} files. Skipped {skipped} files.")


def raise_error(error):
    raise error


def search(db, query):
    # Split snake_case and dotted names the same way as the FTS5 tokenizer.
    words = list(dict.fromkeys(re.findall(r"[^\W_]+", query.lower())))
    if not words:
        raise ValueError("Enter a symbol name or keywords.")
    keywords = [word for word in words if word not in STOP] or words
    expression = " OR ".join(f'"{word}"' for word in keywords)
    return db.execute("""
        SELECT path, first, last, kind, name FROM symbols
        WHERE symbols MATCH ?
        ORDER BY bm25(symbols, 5.0, 1.0), path, first, name
        LIMIT 5
    """, (expression,)).fetchall()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(".codefind.sqlite3"))
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("index").add_argument("folder", type=Path)
    commands.add_parser("search").add_argument("query")
    args = parser.parse_args()
    try:
        if args.action == "index":
            with closing(sqlite3.connect(args.db)) as db:
                build_index(db, args.folder.resolve())
            return
        if not args.db.is_file():
            raise ValueError("Run 'python3 codefind.py index .' first.")
        with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            root = db.execute("SELECT root FROM codefind_project").fetchone()[0]
            results = search(db, args.query)
            print(f"Source: {root}")
            for rank, (path, first, last, kind, name) in enumerate(results, 1):
                print(f"{rank}. {path}:{first}-{last}  {kind} {name}")
            if not results:
                print("No keyword matches.")
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
