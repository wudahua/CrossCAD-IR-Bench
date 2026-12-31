"""Fusion 360 Gallery Reconstruction fetcher.

Supports:
1. Streaming archive download (`.7z` / `.zip`) from AWS S3 or custom mirror with
   selective member extraction and immediate temporary archive deletion.
2. Public Hugging Face datasets-server row pagination (`hf_datasets_server_row`,
   e.g. `chandar-lab/Fusion360-ds`) when the upstream Autodesk S3 bucket returns 403.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from .common import (
    FetchError,
    atomic_write_bytes,
    download_bytes,
    download_to_file,
    sniff_payload_bytes,
    sniff_payload_header,
    verify_sha256,
)

S3_BASE_URL = "https://fusion-360-gallery-dataset.s3.us-west-2.amazonaws.com/reconstruction/"
HF_DATASETS_SERVER_ROWS_URL = "https://datasets-server.huggingface.co/rows"
DEFAULT_HF_FUSION_REPO = "chandar-lab/Fusion360-ds"


def _extract_archive_members(archive_path: Path, members: list[str], dest_dir: Path) -> None:
    """Extract only requested archive members from `.zip` or `.7z` archives."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    if archive_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(archive_path, "r") as zf:
            names = set(zf.namelist())
            for m in members:
                if m in names:
                    zf.extract(m, path=dest_dir)
                else:
                    raise FetchError(f"ZIP member not found in {archive_path.name}: {m}")
        return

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


def _normalize_hf_fusion_row(row: dict[str, Any]) -> bytes:
    """Parse a `chandar-lab/Fusion360-ds` row into deterministic UTF-8 LF JSON bytes."""
    raw_desc = row.get("json_desc")
    if isinstance(raw_desc, dict):
        parsed = raw_desc
    elif isinstance(raw_desc, str):
        try:
            parsed = json.loads(raw_desc)
        except json.JSONDecodeError:
            parsed = ast.literal_eval(raw_desc)
    else:
        raise FetchError(f"Unsupported json_desc type for Fusion 360 row uid={row.get('uid')!r}")
    if not isinstance(parsed, dict):
        raise FetchError(f"Expected dict json_desc for Fusion 360 row uid={row.get('uid')!r}")
    return (json.dumps(parsed, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _fetch_hf_datasets_server_items(
    items: list[dict[str, Any]],
    out_dir: Path,
    *,
    hf_token: str | None = None,
    timeout: float = 60.0,
) -> dict[str, Path]:
    """Batch-fetch Fusion 360 rows from Hugging Face datasets-server by contiguous index ranges."""
    resolved: dict[str, Path] = {}
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for item in items:
        repo = item.get("source_ref") or DEFAULT_HF_FUSION_REPO
        split = str(item.get("split") or "validation")
        groups.setdefault((repo, split), []).append(item)

    headers: dict[str, str] = {}
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"

    for (repo, split), group in groups.items():
        by_index: dict[int, dict[str, Any]] = {}
        for it in group:
            if not isinstance(it.get("row_index"), int):
                raise FetchError(
                    f"Fusion 360 hf_datasets_server_row item {it['item_id']} missing integer row_index."
                )
            by_index[int(it["row_index"])] = it
        indices = sorted(by_index)
        pos = 0
        while pos < len(indices):
            start = indices[pos]
            end = start
            pos += 1
            while pos < len(indices) and indices[pos] - start < 100:
                end = indices[pos]
                pos += 1
            length = end - start + 1
            url = (
                f"{HF_DATASETS_SERVER_ROWS_URL}?dataset={repo}"
                f"&config=default&split={split}&offset={start}&length={length}"
            )
            raw = download_bytes(url, timeout=timeout, headers=headers)
            sniff_payload_bytes(raw, "json", source_label=url)
            payload = json.loads(raw.decode("utf-8"))
            rows_map = {int(r["row_idx"]): r["row"] for r in payload.get("rows") or []}
            for idx in range(start, end + 1):
                if idx not in by_index:
                    continue
                item = by_index[idx]
                row = rows_map.get(idx)
                if row is None:
                    raise FetchError(f"HF datasets-server missing row_idx={idx} for {repo}/{split}")
                data = _normalize_hf_fusion_row(row)
                sniff_payload_bytes(data, "json", source_label=f"{repo}:{idx}")
                member = item.get("archive_member") or f"{item['item_id']}.json"
                dest = out_dir / item["item_id"] / Path(member).name
                atomic_write_bytes(dest, data)
                try:
                    verify_sha256(dest, item["sha256"], normalize_lf=True)
                except Exception:
                    dest.unlink(missing_ok=True)
                    raise
                resolved[item["item_id"]] = dest
    return resolved


def fetch_fusion360_items(
    items: list[dict[str, Any]],
    cache_dir: Path,
    *,
    local_archive_dir: Path | None = None,
    mirror_url: str | None = None,
    hf_token: str | None = None,
    timeout: float = 600.0,
) -> dict[str, Path]:
    """Fetch Fusion 360 Gallery JSON items, deleting temporary archives immediately."""
    out_dir = Path(cache_dir) / "fusion360_gallery"
    out_dir.mkdir(parents=True, exist_ok=True)
    effective_mirror = mirror_url or os.environ.get("BENCH_DATA_MIRROR_URL")
    effective_hf_token = hf_token or os.environ.get("HF_TOKEN")
    resolved: dict[str, Path] = {}
    pending_hf: list[dict[str, Any]] = []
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
        if item.get("fetch_mode") == "hf_datasets_server_row":
            pending_hf.append(item)
        else:
            pending_by_archive.setdefault(item["source_ref"], []).append(item)

    if pending_hf:
        resolved.update(
            _fetch_hf_datasets_server_items(
                pending_hf,
                out_dir,
                hf_token=effective_hf_token,
                timeout=min(timeout, 120.0),
            )
        )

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
                    download_to_file(
                        url,
                        tmp_archive,
                        expected_kind="archive",
                        timeout=max(timeout, 600.0),
                    )
                    downloaded_temp = True
                    archive_to_extract = tmp_archive

                extract_dir = tmp_root / "extracted"
                _extract_archive_members(archive_to_extract, members, extract_dir)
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
                # Immediately delete huge temporary archive to protect runner disk.
                if downloaded_temp and tmp_archive.exists():
                    tmp_archive.unlink(missing_ok=True)
    return resolved
