"""What the controller sends to an installed worker, so a worker PC never needs a clone of the repository.

Runtime bundle: the code and small shared data that the pipeline scripts need (pipeline/, channels/, the worker
scripts, the text files under research/). It is a gzip tar built from the controller's checkout and cached by a
fingerprint of its files; the fingerprint is its version. A worker downloads it again only when the version
changes, and updates its own agent file from it.

Workspace: the folders one task works in (for example videos/<id>), sent as a tar per task. Big media (*.mp4,
*.mov, the 3D frame cache) and files over 200 MB stay out.

The worker extracts both into one folder that has the same layout as the repository, because the pipeline scripts
find their root with Path(__file__).parents[2].
"""
import hashlib
import io
import tarfile
import threading
from pathlib import Path

RUNTIME_DIRS = ("pipeline", "channels", "studio/scripts")
RUNTIME_FILES = ("studio/__init__.py", "studio/workers/__init__.py", "studio/workers/agent.py",
                 "studio/workers/probe.py", "studio/worker-requirements.txt")
RESEARCH_EXT = {".json", ".md", ".yaml", ".yml", ".txt", ".csv"}
SKIP_PARTS = {"node_modules", "out", "__pycache__", ".git", "3d-cache"}
SKIP_EXT = {".mp4", ".mov", ".mkv", ".pyc"}
MAX_FILE = 200 * 2**20


def _skip(rel):
    parts = rel.split("/")
    return bool(SKIP_PARTS.intersection(parts)) or Path(rel).suffix.lower() in SKIP_EXT


def runtime_files(root):
    root = Path(root)
    out = []
    for d in RUNTIME_DIRS:
        for p in sorted((root / d).rglob("*")):
            rel = p.relative_to(root).as_posix()
            if p.is_file() and not _skip(rel) and p.stat().st_size <= MAX_FILE:
                out.append(rel)
    for rel in RUNTIME_FILES:
        if (root / rel).is_file():
            out.append(rel)
    research = root / "research"
    if research.is_dir():
        for p in sorted(research.rglob("*")):
            rel = p.relative_to(root).as_posix()
            if p.is_file() and p.suffix.lower() in RESEARCH_EXT and not _skip(rel):
                out.append(rel)
    return out


def _tar(root, rels):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=6) as tf:
        for rel in rels:
            p = Path(root) / rel
            info = tarfile.TarInfo(rel)
            st = p.stat()
            info.size, info.mtime, info.mode = st.st_size, int(st.st_mtime), 0o644
            with open(p, "rb") as f:
                tf.addfile(info, f)
    return buf.getvalue()


class Runtime:
    """Builds the runtime bundle on demand; rebuilds only when a file changed (path, size, mtime)."""

    def __init__(self, root):
        self.root = Path(root)
        self.lock = threading.Lock()
        self._fp, self._version, self._data = None, None, None

    def _fingerprint(self, rels):
        h = hashlib.sha256()
        for rel in rels:
            st = (self.root / rel).stat()
            h.update(f"{rel}\0{st.st_size}\0{st.st_mtime_ns}\n".encode())
        return h.hexdigest()

    def get(self):
        """(version, gzip tar bytes). The version is the hash of the file contents, so two controllers with the
        same files give the same version."""
        with self.lock:
            rels = runtime_files(self.root)
            fp = self._fingerprint(rels)
            if fp != self._fp:
                h = hashlib.sha256()
                for rel in rels:
                    h.update(rel.encode() + b"\0" + hashlib.sha256((self.root / rel).read_bytes()).digest())
                self._version, self._data, self._fp = h.hexdigest()[:16], _tar(self.root, rels), fp
            return self._version, self._data

    def version(self):
        return self.get()[0]


def workspace_tar(root, dirs):
    """Gzip tar of the given repository folders (task workspace). Missing folders are skipped."""
    root = Path(root)
    rels = []
    for d in dirs:
        base = root / d
        if base.is_file():
            rels.append(d)
            continue
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            rel = p.relative_to(root).as_posix()
            if p.is_file() and not _skip(rel) and p.stat().st_size <= MAX_FILE:
                rels.append(rel)
    return _tar(root, rels)
