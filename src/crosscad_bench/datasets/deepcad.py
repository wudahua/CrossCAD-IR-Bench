"""DeepCAD fetcher with 3-tier anti-rate-limit fallback chain."""

from __future__ import annotations

import json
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
    download_to_file,
    sniff_payload_bytes,
    sniff_payload_header,
    verify_sha256,
)

DEFAULT_HF_JSONL_URL = (
    "https://huggingface.co/datasets/TruongSinhAI/deepcad_prompt_json/resolve/main/test_cleaned.jsonl"
)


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


def _try_tier3_explicit_fallback(item: dict[str, Any], *, timeout: float) -> bytes | None:
    fallback_url = item.get("fallback_url")
    if not fallback_url:
        return None
    data = download_bytes(str(fallback_url), timeout=timeout)
    sniff_payload_bytes(data, "json", source_label=str(fallback_url))
    return data


def _fetch_hf_jsonl_batch(
    items: list[dict[str, Any]],
    out_dir: Path,
    *,
    hf_token: str | None = None,
    timeout: float = 300.0,
) -> dict[str, Path]:
    """Stream `test_cleaned.jsonl` once into `.cache/datasets/deepcad/_source/` and extract targets."""
    source_jsonl = out_dir / "_source" / "test_cleaned.jsonl"
    if not source_jsonl.is_file() or source_jsonl.stat().st_size == 0:
        headers: dict[str, str] = {}
        if hf_token:
            headers["Authorization"] = f"Bearer {hf_token}"
        url = str(items[0].get("source_url") or DEFAULT_HF_JSONL_URL)
        download_to_file(
            url,
            source_jsonl,
            expected_kind="json",
            timeout=max(timeout, 300.0),
            headers=headers,
        )

    needed_by_uid: dict[str, dict[str, Any]] = {}
    for it in items:
        uid = str(it.get("archive_member") or it["item_id"]).replace("\\", "/")
        needed_by_uid[uid] = it

    resolved: dict[str, Path] = {}
    with source_jsonl.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not needed_by_uid:
                break
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            uid = str(row.get("uid") or "").replace("\\", "/")
            if uid not in needed_by_uid:
                continue
            item = needed_by_uid.pop(uid)
            raw_out = row.get("output")
            parsed = json.loads(raw_out) if isinstance(raw_out, str) else raw_out
            if not isinstance(parsed, dict):
                raise FetchError(f"Invalid DeepCAD JSONL output for uid={uid!r}")
            data = (json.dumps(parsed, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            sniff_payload_bytes(data, "json", source_label=f"hf_jsonl:{uid}")
            dest = out_dir / f"{uid}.json"
            atomic_write_bytes(dest, data)
            try:
                verify_sha256(dest, item["sha256"], normalize_lf=True)
            except Exception:
                dest.unlink(missing_ok=True)
                raise
            resolved[item["item_id"]] = dest

    if needed_by_uid:
        missing = sorted(needed_by_uid)[:5]
        raise FetchError(f"Missing DeepCAD UIDs in {source_jsonl.name}: {missing}")
    return resolved


def fetch_deepcad_items(
    items: list[dict[str, Any]],
    cache_dir: Path,
    *,
    local_archive_dir: Path | None = None,
    mirror_url: str | None = None,
    hf_token: str | None = None,
    timeout: float = 60.0,
) -> dict[str, Path]:
    """Fetch DeepCAD JSON items via 3-tier anti-rate-limit fallback chain."""
    out_dir = Path(cache_dir) / "deepcad"
    out_dir.mkdir(parents=True, exist_ok=True)
    effective_mirror = mirror_url or os.environ.get("BENCH_DATA_MIRROR_URL")
    effective_hf_token = hf_token or os.environ.get("HF_TOKEN")
    resolved: dict[str, Path] = {}
    pending_jsonl: list[dict[str, Any]] = []
    pending_single: list[dict[str, Any]] = []

    for item in items:
        member = item.get("archive_member") or f"{item['item_id']}.json"
        dest_name = member if member.endswith(".json") else f"{member}.json"
        dest = out_dir / dest_name.lstrip("/")
        if dest.is_file():
            try:
                sniff_payload_header(dest, "json")
                verify_sha256(dest, item["sha256"], normalize_lf=True)
                resolved[item["item_id"]] = dest
                continue
            except FetchError:
                dest.unlink(missing_ok=True)
        if item.get("fetch_mode") == "hf_jsonl_uid" and not local_archive_dir and not effective_mirror:
            pending_jsonl.append(item)
        else:
            pending_single.append(item)

    if pending_jsonl:
        resolved.update(
            _fetch_hf_jsonl_batch(
                pending_jsonl,
                out_dir,
                hf_token=effective_hf_token,
                timeout=max(timeout, 300.0),
            )
        )

    for item in pending_single:
        member = item.get("archive_member") or f"{item['item_id']}.json"
        dest_name = member if member.endswith(".json") else f"{member}.json"
        dest = out_dir / dest_name.lstrip("/")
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

        # Tier 3: Optional explicit fallback URL (must serve JSON, never HTML page)
        if payload is None:
            try:
                payload = _try_tier3_explicit_fallback(item, timeout=timeout)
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
