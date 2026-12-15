"""Read-only Python definitions from an immutable source tree."""
import hashlib
import json
import sqlite3
import sys
import tokenize
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import local
from urllib.parse import quote
from zipfile import ZipFile

from codefind import build_index, search

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / "upstream/manifest.json").read_text())
_state = local()


@dataclass(frozen=True)
class Revision:
    repository: str | None
    commit: str
    prefix: str = ""

    def url(self, path, start, end):
        if not self.repository:
            return None
        filename = quote(f"{self.prefix}/{path}".lstrip("/"))
        anchor = f"L{start}" if start == end else f"L{start}-L{end}"
        return f"https://github.com/{self.repository}/blob/{self.commit}/{filename}#{anchor}"

    def cite(self, name, path, start, end):
        label = f"{name} | {path}:{start}-{end} @ {self.commit[:12]}"
        url = self.url(path, start, end)
        if url:
            return f"[{label}]({url})"
        return f"[{name} | {path}:{start}-{end} @ {self.commit}]"


REQUESTS = Revision(MANIFEST["repository"], MANIFEST["commit"], MANIFEST["prefix"])


def bundled_files(legacy=False):
    archive = ROOT / "requests-source.zip"
    expected = json.loads((ROOT / "checksums.json").read_text())[archive.name]
    if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
        raise ValueError("Requests snapshot checksum mismatch")
    with ZipFile(archive) as source:
        files = {p: source.read(p) for p in source.namelist() if p.endswith(".py")}
    if legacy:
        return files
    # The distribution patched one function. Restore the upstream bytes before indexing.
    files["utils.py"] = (ROOT / "upstream/utils.py.txt").read_bytes()
    if files.keys() != MANIFEST["blobs"].keys():
        raise ValueError("Unexpected Requests source file list")
    for path, data in files.items():
        blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
        if blob != MANIFEST["blobs"][path]:
            raise ValueError(f"Wrong upstream Git blob for {path}")
    return files


def index_files(sources):
    db = sqlite3.connect(":memory:")
    files = {}
    symbols = {}
    try:
        with TemporaryDirectory() as folder, redirect_stdout(sys.stderr):
            root = Path(folder)
            for name, data in sources.items():
                path = root / name
                if Path(name).is_absolute() or ".." in Path(name).parts:
                    raise ValueError("Invalid source path")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            build_index(db, root)
            # Keep source-only modules in the file count even without definitions.
            for path in sources:
                try:
                    with tokenize.open(root / path) as source:
                        files[path] = source.read().split("\n")
                except (SyntaxError, UnicodeError):
                    continue  # build_index already reported the skipped file
            for path, first, last, name in db.execute("SELECT path, first, last, name FROM symbols"):
                symbols[f"{path}:{first}"] = (path, first, last, name)
        return db, files, symbols
    except Exception:
        db.close()
        raise


def snapshot():
    if not hasattr(_state, "index"):
        _state.index = index_files(bundled_files())
    return _state.index


def revision():
    return getattr(_state, "revision", REQUESTS)


def use_repository(root, ref):
    """Called only at stdio startup. No MCP tool accepts paths or Git options."""
    from git_source import read_commit
    source, files = read_commit(root, ref)
    _state.index = index_files(files)
    _state.revision = source
    print(f"Indexed commit {source.commit}", file=sys.stderr)


def definition(symbol_id):
    _, _, symbols = snapshot()
    if symbol_id not in symbols:
        raise ValueError("Unknown definition. Use an ID returned by search_code.")
    return symbols[symbol_id]


def find(question):
    db, _, _ = snapshot()
    src = revision()
    return [
        dict(id=f"{path}:{first}", name=name, kind=kind, path=path, start=first, end=last,
             commit=src.commit, url=src.url(path, first, last))
        for path, first, last, kind, name in search(db, question)
    ]


def read_lines(symbol_id):
    path, first, last, _ = definition(symbol_id)
    return snapshot()[1][path][first - 1:last]
