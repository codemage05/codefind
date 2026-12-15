"""Load tracked Python blobs without checking out files or executing repository code."""
import re
import subprocess
from pathlib import Path, PurePosixPath

from codefind import SKIP


def github_slug(remote):
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
        r"([\w.-]+/[\w.-]+?)(?:\.git)?/?", remote, re.ASCII)
    if match and not any(p in (".", "..") for p in match[1].split("/")):
        return match[1]
    return None


def read_commit(root, ref):
    from snapshot import Revision
    root = Path(root).resolve(strict=True)

    def git(*args, data=None, optional=False):
        result = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(root), *args],
            input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode and not optional:
            raise ValueError(f"Git {args[0]} failed. Check repository and revision.")
        return result.stdout

    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("Select the repository root, not a subdirectory.")
    sha = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    remote = git("config", "--get", "remote.origin.url", optional=True).decode().strip()
    paths = []
    ids = []
    total = 0
    for entry in git("ls-tree", "-rlz", "--full-tree", sha).split(b"\0"):
        if not entry:
            continue
        info, raw = entry.split(b"\t", 1)
        mode, _, oid, size = info.split()
        if mode not in (b"100644", b"100755") or not raw.endswith(b".py"):
            continue
        path = raw.decode("utf-8")
        if any(c in path for c in "\r\n\\") or any(
                d.startswith(".") or d in SKIP for d in PurePosixPath(path).parts[:-1]):
            continue
        total += int(size)
        if total > 64 * 1024 * 1024 or len(paths) >= 10000:
            raise ValueError("Select a smaller repository (64 MiB or 10,000 Python files max).")
        paths.append(path)
        ids.append(oid)
    if not ids:
        raise ValueError("No tracked Python files at this revision.")
    # Only immutable object IDs go to Git, including for paths containing spaces.
    blobs = git("cat-file", "--batch", data=b"\n".join(ids) + b"\n")
    files = {}
    pos = 0
    for path, oid in zip(paths, ids):
        end = blobs.index(b"\n", pos)
        actual, kind, length = blobs[pos:end].split()
        if (actual, kind) != (oid, b"blob"):
            raise ValueError("Unexpected Git object")
        pos = end + 1
        files[path] = blobs[pos:pos + int(length)]
        pos += int(length) + 1
    return Revision(github_slug(remote), sha), files
