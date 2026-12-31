"""Manifest loading, schema checks, deterministic sharding, and SHA-256 helpers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

MANIFEST_SCHEMA_V1 = "crosscad-bench-manifest/1"
SUPPORTED_DATASETS = frozenset(
    {"synthetic_mit", "deepcad", "freecad_library", "fusion360_gallery"}
)


class ManifestError(ValueError):
    """Raised when a benchmark manifest fails validation."""


def compute_sha256(path: Path, *, normalize_lf: bool = False) -> str:
    """Compute SHA-256 hex digest of a file (optionally normalizing CRLF -> LF)."""
    data = Path(path).read_bytes()
    if normalize_lf:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def load_manifest(path: Path) -> dict[str, Any]:
    """Load and validate a `crosscad-bench-manifest/1` JSON manifest."""
    manifest_path = Path(path)
    if not manifest_path.is_file():
        raise ManifestError(f"Manifest not found: {manifest_path}")
    raw = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict):
        raise ManifestError("Manifest root must be a JSON object.")
    if raw.get("manifest_schema") != MANIFEST_SCHEMA_V1:
        raise ManifestError(
            f"Unsupported manifest_schema: {raw.get('manifest_schema')!r} "
            f"(expected {MANIFEST_SCHEMA_V1!r})."
        )
    if not isinstance(raw.get("seed"), int):
        raise ManifestError("Manifest requires integer 'seed'.")
    if not isinstance(raw.get("crosscad_ir_target"), str) or not raw["crosscad_ir_target"]:
        raise ManifestError("Manifest requires non-empty string 'crosscad_ir_target'.")
    items = raw.get("items")
    if not isinstance(items, list) or not items:
        raise ManifestError("Manifest 'items' must be a non-empty list.")
    seen_ids: set[str] = set()
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise ManifestError(f"Manifest item[{idx}] must be an object.")
        for key in ("dataset", "item_id", "license", "fetch_mode", "source_ref", "sha256"):
            val = item.get(key)
            if not isinstance(val, str) or not val.strip():
                raise ManifestError(f"Manifest item[{idx}] missing non-empty string '{key}'.")
        ds = item["dataset"]
        if ds not in SUPPORTED_DATASETS:
            raise ManifestError(f"Manifest item[{idx}] has unsupported dataset {ds!r}.")
        item_id = item["item_id"]
        if item_id in seen_ids:
            raise ManifestError(f"Duplicate item_id in manifest: {item_id!r}.")
        seen_ids.add(item_id)
        sha = item["sha256"]
        if len(sha) != 64 or not all(ch in "0123456789abcdefABCDEF" for ch in sha):
            raise ManifestError(f"Manifest item[{idx}] ({item_id}) has invalid sha256: {sha!r}.")
    return raw


def slice_shard(
    items: list[dict[str, Any]],
    *,
    shard_index: int = 0,
    shard_total: int = 1,
    dataset_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Filter by dataset (optional) and select a deterministic disjoint shard."""
    if shard_total < 1:
        raise ValueError(f"shard_total must be >= 1, got {shard_total}")
    if shard_index < 0 or shard_index >= shard_total:
        raise ValueError(f"shard_index {shard_index} out of range [0, {shard_total})")
    filtered = items
    if dataset_filter and dataset_filter != "all":
        filtered = [it for it in items if it["dataset"] == dataset_filter]
    return [it for i, it in enumerate(filtered) if i % shard_total == shard_index]
