"""DeepCAD fetcher with 3-tier anti-rate-limit fallback chain."""

from __future__ import annotations

import os
import tarfile
import zipfile
from pathlib import Path
from typing import Any

from .common import (
    FetchError,
    FetchRateLimitedError,
    atomic_write_bytes,
    download_bytes,
    sniff_payload_bytes,
    sniff_payload_header,
    verify_sha256,
)

DEFAULT_HYPERAI_FALLBACK = "https://hyper.ai/datasets/5911"


def _extract_from_local_dir(local_dir: Path, member: str) -> bytes | None:
    """Locate a member directly under local_dir or inside a tar/zip archive inside it."""
    direct = local_dir / member
    if direct.is_file():
        return direct.read_bytes()
    alt = local_dir / Path(member).name
    if alt.is_file():
        return alt.read_bytes()
    for tar_name in ("cad_json.tar.gz", "cad_json.tgz", "cad_json.tar"):
        tar_path = local_dir / tar_name
        if tar_path.is_file():
            with tarfile.open(tar_path, "r:*") as tf:
                try:
                    info = tf.getmember(member)
                except KeyError:
                    info = tf.getmember("./" + member.lstrip("./"))
                fh = tf.extractfile(info)
                if fh is not None:
                    return fh.read()
    zip_path = local_dir / "cad_json.zip"
    if zip_path.is_file():
        with zipfile.ZipFile(zip_path, "r") as zf:
            if member in zf.namelist():
                return zf.read(member)
    return None


def _try_tier1_mirror_or_local(
    item: dict[str, Any],
    *,
    local_archive_dir: Path | None,
    mirror_url: str | None,
    timeout: float,
) -> bytes | None:
    member = item.get("archive_member") or item["source_ref"]
    if local_archive_dir:
        found = _extract_from_local_dir(Path(local_archive_dir), member)
        if found is not None:
            return found
    if mirror_url:
        url = f"{mirror_url.rstrip('/')}/deepcad/{member.lstrip('/')}"
        return download_bytes(url, timeout=timeout)
    return None


def _try_tier2_huggingface(item: dict[str, Any], *, hf_token: str | None) -> bytes | None:
    repo_id = item.get("source_ref", "")
    member = item.get("archive_member")
    if not repo_id or "/" not in repo_id or repo_id.startswith(("http://", "https://")) or not member:
        return None
    try:
        from huggingface_hub import hf_hub_download  # type: ignore[import-not-found]
    except ImportError:
        return None
    path = hf_hub_download(
        repo_id=repo_id,
        filename=member,
        repo_type="dataset",
        token=hf_token,
    )
    return Path(path).read_bytes()


def _try_tier3_official_fallback(item: dict[str, Any], *, timeout: float) -> bytes:
    fallback_url = item.get("fallback_url") or DEFAULT_HYPERAI_FALLBACK
    data = download_bytes(fallback_url, timeout=timeout)
    sniff_payload_bytes(data, "json", source_label=fallback_url)
    return data


def fetch_deepcad_items(
    items: list[dict[str, Any]],
    cache_dir: Path,
    *,
    local_archive_dir: Path | None = None,
    mirror_url: str | None = None,
    hf_token: str | None = None,
    timeout: float = 60.0,
) -> dict[str, Path]:
    """Fetch DeepCAD `cad_json` items via 3-tier anti-rate-limit fallback chain."""
    out_dir = Path(cache_dir) / "deepcad"
    out_dir.mkdir(parents=True, exist_ok=True)
    effective_mirror = mirror_url or os.environ.get("BENCH_DATA_MIRROR_URL")
    effective_hf_token = hf_token or os.environ.get("HF_TOKEN")
    resolved: dict[str, Path] = {}

    for item in items:
        member = item.get("archive_member") or f"{item['item_id']}.json"
        dest = out_dir / member.lstrip("/")
        if dest.is_file():
            try:
                sniff_payload_header(dest, "json")
                verify_sha256(dest, item["sha256"], normalize_lf=True)
                resolved[item["item_id"]] = dest
                continue
            except FetchError:
                dest.unlink(missing_ok=True)

        errors: list[str] = []
        payload: bytes | None = None
        rate_limited = False

        # Tier 1: custom mirror URL or local pre-staged archive directory
        try:
            payload = _try_tier1_mirror_or_local(
                item,
                local_archive_dir=local_archive_dir,
                mirror_url=effective_mirror,
                timeout=timeout,
            )
            if payload is not None:
                sniff_payload_bytes(payload, "json", source_label=f"tier1:{item['item_id']}")
        except FetchRateLimitedError as exc:
            rate_limited = True
            errors.append(f"tier1: {exc}")
            payload = None
        except FetchError as exc:
            errors.append(f"tier1: {exc}")
            payload = None

        # Tier 2: Hugging Face mirror with optional HF_TOKEN
        if payload is None:
            try:
                payload = _try_tier2_huggingface(item, hf_token=effective_hf_token)
                if payload is not None:
                    sniff_payload_bytes(payload, "json", source_label=f"tier2:{item['item_id']}")
            except FetchRateLimitedError as exc:
                rate_limited = True
                errors.append(f"tier2: {exc}")
                payload = None
            except Exception as exc:  # noqa: BLE001
                errors.append(f"tier2: {exc}")
                payload = None

        # Tier 3: Official / HyperAI fallback URL
        if payload is None:
            try:
                payload = _try_tier3_official_fallback(item, timeout=timeout)
            except FetchRateLimitedError as exc:
                rate_limited = True
                errors.append(f"tier3: {exc}")
                payload = None
            except FetchError as exc:
                errors.append(f"tier3: {exc}")
                payload = None

        if payload is None:
            detail = "; ".join(errors) if errors else "no mirror configured"
            if rate_limited:
                raise FetchRateLimitedError(
                    f"FETCH_RATE_LIMITED fetching DeepCAD item {item['item_id']}: {detail}"
                )
            raise FetchError(f"Failed fetching DeepCAD item {item['item_id']}: {detail}")

        atomic_write_bytes(dest, payload)
        try:
            verify_sha256(dest, item["sha256"], normalize_lf=True)
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        resolved[item["item_id"]] = dest
    return resolved
