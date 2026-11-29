"""内容寻址文件仓库：按 sha256 分目录，相同内容只存一份（T-011）。"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def store(root: Path, src: Path, kind: str) -> tuple[str, Path]:
    """存入 artifacts/<kind>/<sha前2>/<sha>.<ext>；返回 (sha, 相对路径)。"""
    sha = sha256_file(src)
    ext = src.suffix.lower()
    rel = Path("artifacts") / kind / sha[:2] / f"{sha}{ext}"
    dst = Path(root) / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    return sha, rel


def blob_path(root: Path, rel: str | Path) -> Path:
    return Path(root) / rel
