"""FreeCAD-library fetcher: pinned Git commit SHA only, raw HTTP or sparse git checkout."""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .common import (
    FetchError,
    atomic_write_bytes,
    download_bytes,
    sniff_payload_bytes,
    sniff_payload_header,
    verify_sha256,
)

COMMIT_SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
SPARSE_CHECKOUT_THRESHOLD = 100
DEFAULT_REPO_URL = "https://github.com/FreeCAD/FreeCAD-library.git"


def validate_pinned_commit(commit: str | None) -> str:
    """Require an immutable 40-char hexadecimal commit SHA (forbid floating branch names)."""
    if not commit or not COMMIT_SHA_RE.fullmatch(commit.strip()):
        raise FetchError(
            f"FreeCAD-library requires a pinned 40-char commit SHA, got {commit!r} "
            "(floating branches like master/main are forbidden)."
        )
    return commit.strip().lower()


def build_raw_url(pinned_commit: str, relpath: str) -> str:
    sha = validate_pinned_commit(pinned_commit)
    clean_rel = relpath.lstrip("/").replace("\\", "/")
    return f"https://raw.githubusercontent.com/FreeCAD/FreeCAD-library/{sha}/{clean_rel}"


def fetch_freecad_library_items(
    items: list[dict[str, Any]],
    cache_dir: Path,
    *,
    repo_url: str = DEFAULT_REPO_URL,
    timeout: float = 60.0,
) -> dict[str, Path]:
    """Fetch `.FCStd` items from FreeCAD-library into cache_dir with SHA-256 verification."""
    out_dir = Path(cache_dir) / "freecad_library"
    out_dir.mkdir(parents=True, exist_ok=True)
    resolved: dict[str, Path] = {}
    pending: list[dict[str, Any]] = []

    for item in items:
        validate_pinned_commit(item.get("pinned_commit"))
        rel = item["source_ref"].lstrip("/").replace("\\", "/")
        dest = out_dir / item["pinned_commit"].lower() / rel
        if dest.is_file():
            try:
                sniff_payload_header(dest, "fcstd")
                verify_sha256(dest, item["sha256"])
                resolved[item["item_id"]] = dest
                continue
            except FetchError:
                dest.unlink(missing_ok=True)
        pending.append(item)

    if not pending:
        return resolved

    if len(pending) <= SPARSE_CHECKOUT_THRESHOLD:
        for item in pending:
            commit = validate_pinned_commit(item["pinned_commit"])
            rel = item["source_ref"].lstrip("/").replace("\\", "/")
            url = build_raw_url(commit, rel)
            data = download_bytes(url, timeout=timeout)
            sniff_payload_bytes(data, "fcstd", source_label=url)
            dest = out_dir / commit / rel
            atomic_write_bytes(dest, data)
            try:
                verify_sha256(dest, item["sha256"])
            except Exception:
                dest.unlink(missing_ok=True)
                raise
            resolved[item["item_id"]] = dest
        return resolved

    # Large batch (> 100): group by pinned commit and sparse-checkout once per commit.
    by_commit: dict[str, list[dict[str, Any]]] = {}
    for item in pending:
        by_commit.setdefault(validate_pinned_commit(item["pinned_commit"]), []).append(item)

    for commit, group in by_commit.items():
        relpaths = sorted({it["source_ref"].lstrip("/").replace("\\", "/") for it in group})
        with tempfile.TemporaryDirectory(prefix="fc_lib_sparse_") as td:
            clone_dir = Path(td) / "repo"
            _run_git(["clone", "--filter=blob:none", "--no-checkout", repo_url, str(clone_dir)])
            _run_git(["-C", str(clone_dir), "sparse-checkout", "init", "--no-cone"])
            _run_git(["-C", str(clone_dir), "sparse-checkout", "set", *relpaths])
            _run_git(["-C", str(clone_dir), "checkout", commit])
            for item in group:
                rel = item["source_ref"].lstrip("/").replace("\\", "/")
                src = clone_dir / rel
                if not src.is_file():
                    raise FetchError(f"Missing sparse-checkout target {rel} at {commit}")
                sniff_payload_header(src, "fcstd")
                verify_sha256(src, item["sha256"])
                dest = out_dir / commit / rel
                atomic_write_bytes(dest, src.read_bytes())
                resolved[item["item_id"]] = dest
    return resolved


def _run_git(args: list[str]) -> None:
    proc = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise FetchError(f"git {' '.join(args)} failed: {proc.stderr.strip() or proc.stdout.strip()}")
