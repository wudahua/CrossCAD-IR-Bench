"""Fusion 360 Gallery Reconstruction fetcher (AWS S3 selective extract + immediate .7z cleanup)."""

from __future__ import annotations

import os
import shutil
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

S3_BASE_URL = "https://fusion-360-gallery-dataset.s3.us-west-2.amazonaws.com/reconstruction/"


def _extract_7z_members(archive_path: Path, members: list[str], dest_dir: Path) -> None:
    """Extract only requested archive members using 7z/7zz CLI or optional py7zr."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    seven_zip = shutil.which("7z") or shutil.which("7zz")
    if seven_zip:
        proc = subprocess.run(
            [seven_zip, "x", str(archive_path), f"-o{dest_dir}", "-y", *members],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise FetchError(
                f"7z extraction failed for {archive_path.name}: "
                f"{proc.stderr.strip() or proc.stdout.strip()}"
            )
        return
    try:
        import py7zr  # type: ignore[import-not-found]
    except ImportError as exc:
        raise FetchError(
            "Neither `7z`/`7zz` nor `py7zr` is available to extract Fusion 360 .7z archives."
        ) from exc
    with py7zr.SevenZipFile(archive_path, mode="r") as zf:
        zf.extract(path=dest_dir, targets=members)


def _resolve_archive_url(source_ref: str, *, mirror_url: str | None = None) -> str:
    if mirror_url:
        base = mirror_url.rstrip("/")
        filename = source_ref.rsplit("/", 1)[-1]
        return f"{base}/fusion360_gallery/{filename}"
    if source_ref.startswith(("http://", "https://")):
        return source_ref
    return S3_BASE_URL + source_ref.lstrip("/")


def fetch_fusion360_items(
    items: list[dict[str, Any]],
    cache_dir: Path,
    *,
    local_archive_dir: Path | None = None,
    mirror_url: str | None = None,
    timeout: float = 180.0,
) -> dict[str, Path]:
    """Fetch Fusion 360 Gallery JSON items, deleting temporary .7z archives immediately."""
    out_dir = Path(cache_dir) / "fusion360_gallery"
    out_dir.mkdir(parents=True, exist_ok=True)
    effective_mirror = mirror_url or os.environ.get("BENCH_DATA_MIRROR_URL")
    resolved: dict[str, Path] = {}
    pending_by_archive: dict[str, list[dict[str, Any]]] = {}

    for item in items:
        member = item.get("archive_member") or item["source_ref"].rsplit("/", 1)[-1]
        dest = out_dir / item["item_id"] / Path(member).name
        if dest.is_file():
            try:
                sniff_payload_header(dest, "json")
                verify_sha256(dest, item["sha256"], normalize_lf=True)
                resolved[item["item_id"]] = dest
                continue
            except FetchError:
                dest.unlink(missing_ok=True)
        pending_by_archive.setdefault(item["source_ref"], []).append(item)

    for source_ref, group in pending_by_archive.items():
        archive_filename = source_ref.rsplit("/", 1)[-1]
        members = [it["archive_member"] for it in group if it.get("archive_member")]
        with tempfile.TemporaryDirectory(prefix="f360_dl_") as td:
            tmp_root = Path(td)
            tmp_archive = tmp_root / archive_filename
            downloaded_temp = False
            try:
                local_candidate = (Path(local_archive_dir) / archive_filename) if local_archive_dir else None
                if local_candidate and local_candidate.is_file():
                    archive_to_extract = local_candidate
                else:
                    url = _resolve_archive_url(source_ref, mirror_url=effective_mirror)
                    raw = download_bytes(url, timeout=timeout)
                    sniff_payload_bytes(raw, "archive", source_label=url)
                    tmp_archive.write_bytes(raw)
                    downloaded_temp = True
                    archive_to_extract = tmp_archive

                extract_dir = tmp_root / "extracted"
                _extract_7z_members(archive_to_extract, members, extract_dir)
                for item in group:
                    member = item["archive_member"]
                    src = extract_dir / member
                    if not src.is_file():
                        raise FetchError(f"Archive member not found after extract: {member}")
                    raw_member = src.read_bytes()
                    sniff_payload_bytes(raw_member, "json", source_label=member)
                    dest = out_dir / item["item_id"] / Path(member).name
                    atomic_write_bytes(dest, raw_member)
                    try:
                        verify_sha256(dest, item["sha256"], normalize_lf=True)
                    except Exception:
                        dest.unlink(missing_ok=True)
                        raise
                    resolved[item["item_id"]] = dest
            finally:
                # Immediately delete huge temporary .7z archive to protect runner disk.
                if downloaded_temp and tmp_archive.exists():
                    tmp_archive.unlink(missing_ok=True)
    return resolved
