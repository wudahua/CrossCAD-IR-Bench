"""Unified manifest-driven dataset fetcher."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..manifest import slice_shard
from .common import ChecksumMismatchError, FetchError, FetchRateLimitedError, verify_sha256
from .deepcad import fetch_deepcad_items
from .freecad_library import fetch_freecad_library_items
from .fusion360_gallery import fetch_fusion360_items

__all__ = [
    "ChecksumMismatchError",
    "FetchError",
    "FetchRateLimitedError",
    "fetch_manifest_items",
]


def fetch_manifest_items(
    manifest: dict[str, Any],
    *,
    manifest_dir: Path,
    cache_dir: Path,
    dataset_filter: str | None = None,
    shard_index: int = 0,
    shard_total: int = 1,
    local_archive_dir: Path | None = None,
    mirror_url: str | None = None,
    hf_token: str | None = None,
    timeout: float = 60.0,
) -> dict[str, Path]:
    """Fetch (or verify local synthetic) manifest items for the requested shard."""
    selected = slice_shard(
        manifest["items"],
        shard_index=shard_index,
        shard_total=shard_total,
        dataset_filter=dataset_filter,
    )
    by_ds: dict[str, list[dict[str, Any]]] = {}
    for item in selected:
        by_ds.setdefault(item["dataset"], []).append(item)

    resolved: dict[str, Path] = {}
    if "synthetic_mit" in by_ds:
        for item in by_ds["synthetic_mit"]:
            path = (Path(manifest_dir) / item["source_ref"]).resolve()
            if not path.is_file():
                raise FetchError(f"Synthetic fixture missing: {path}")
            verify_sha256(path, item["sha256"], normalize_lf=True)
            resolved[item["item_id"]] = path

    if "freecad_library" in by_ds:
        resolved.update(
            fetch_freecad_library_items(by_ds["freecad_library"], cache_dir, timeout=timeout)
        )
    if "fusion360_gallery" in by_ds:
        resolved.update(
            fetch_fusion360_items(
                by_ds["fusion360_gallery"],
                cache_dir,
                local_archive_dir=local_archive_dir,
                mirror_url=mirror_url,
                hf_token=hf_token,
                timeout=max(timeout, 600.0),
            )
        )
    if "deepcad" in by_ds:
        resolved.update(
            fetch_deepcad_items(
                by_ds["deepcad"],
                cache_dir,
                local_archive_dir=local_archive_dir,
                mirror_url=mirror_url,
                hf_token=hf_token,
                timeout=timeout,
            )
        )
    return resolved
