"""Shared read-only Requests index, built once on the event loop of each process."""
import hashlib
import json
import sqlite3
import sys
from contextlib import redirect_stdout
from threading import local
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from codefind import build_index, search

ROOT = Path(__file__).resolve().parent

_state = local()


def snapshot():
    if not hasattr(_state, "index"):
        _state.index = _load_index()
    return _state.index


def _load_index():
    archive = ROOT / "requests-source.zip"
    expected = json.loads((ROOT / "checksums.json").read_text())[archive.name]
    if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
        raise ValueError("Requests snapshot checksum mismatch")
    db = sqlite3.connect(":memory:")
    with TemporaryDirectory() as folder, ZipFile(archive) as source:
        source.extractall(folder)
        # MCP reserves stdout for JSON-RPC messages.
        with redirect_stdout(sys.stderr):
            build_index(db, Path(folder))
        files = {name: source.read(name).decode("utf-8").splitlines()
                 for name in source.namelist() if name.endswith(".py")}
    symbols = {}
    for path, first, last, name in db.execute("SELECT path, first, last, name FROM symbols"):
        symbols[f"{path}:{first}"] = (path, first, last, name)
    return db, files, symbols


def definition(symbol_id):
    _, _, symbols = snapshot()
    if symbol_id not in symbols:
        raise ValueError("Unknown definition. Use an ID returned by search_code.")
    return symbols[symbol_id]


def find(question):
    """Return the same five locations for the HTTP and MCP clients."""
    db, _, _ = snapshot()
    return [
        dict(id=f"{path}:{first}", name=name, kind=kind, path=path, start=first, end=last)
        for path, first, last, kind, name in search(db, question)
    ]


def read_lines(symbol_id):
    path, first, last, _ = definition(symbol_id)
    return snapshot()[1][path][first - 1:last]
