#!/usr/bin/env python3
"""Build deterministic 1,000-item stratified manifest `manifests/sample_1000_seed20261231.json`.

Quotas (seed=20261231):
- Track 1 DeepCAD (500): public `TruongSinhAI/deepcad_prompt_json` (`test_cleaned.jsonl`).
- Track 2 FreeCAD-library (300): pinned 40-char commit SHA on GitHub Raw (concurrent fetch).
- Track 3 Fusion 360 Gallery (200): public `chandar-lab/Fusion360-ds` (`validation`, CC-BY-NC-4.0).

All downloaded files stay strictly under `.cache/datasets/` (git-ignored).
"""

from __future__ import annotations

import hashlib
import json
import random
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from crosscad_bench.datasets.common import (
    atomic_write_bytes,
    download_bytes,
    download_to_file,
    sniff_payload_bytes,
)
from crosscad_bench.datasets.deepcad import DEFAULT_HF_JSONL_URL
from crosscad_bench.datasets.fusion360_gallery import (
    DEFAULT_HF_FUSION_REPO,
    HF_DATASETS_SERVER_ROWS_URL,
    _normalize_hf_fusion_row,
)

SEED = 20261231
FREECAD_LIB_COMMIT = "398e28462638aa1ce4d234d187b169a271d557bf"
CACHE_ROOT = Path(".cache/datasets")
OUT_MANIFEST = Path("manifests/sample_1000_seed20261231.json")


def _sha256_lf(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _safe_id(raw: str) -> str:
    return raw.replace("/", "_").replace("\\", "_").replace(" ", "_").replace(".", "_")


def build_deepcad_500() -> list[dict[str, Any]]:
    src_jsonl = CACHE_ROOT / "deepcad" / "_source" / "test_cleaned.jsonl"
    if not src_jsonl.is_file() or src_jsonl.stat().st_size == 0:
        print("[DeepCAD] Streaming test_cleaned.jsonl (23 MB) into .cache/datasets/...")
        download_to_file(DEFAULT_HF_JSONL_URL, src_jsonl, expected_kind="json", timeout=300.0)

    dedup: list[tuple[str, int, str]] = []
    seen: set[str] = set()
    with src_jsonl.open("r", encoding="utf-8") as fh:
        rows = []
        for idx, line in enumerate(fh):
            s = line.strip()
            if not s:
                continue
            row = json.loads(s)
            uid = str(row.get("uid") or "").replace("\\", "/")
            raw_out = row.get("output")
            if uid and raw_out:
                rows.append((uid, idx, raw_out))
    rows.sort(key=lambda x: x[0])
    for r in rows:
        if r[0] not in seen:
            seen.add(r[0])
            dedup.append(r)

    rng = random.Random(SEED)
    chosen = sorted(rng.sample(dedup, 500), key=lambda x: x[0])
    items: list[dict[str, Any]] = []
    out_dir = CACHE_ROOT / "deepcad"
    for uid, row_idx, raw_out in chosen:
        dest = out_dir / f"{uid}.json"
        if dest.is_file() and dest.stat().st_size > 0:
            data = dest.read_bytes()
        else:
            parsed = json.loads(raw_out) if isinstance(raw_out, str) else raw_out
            data = (json.dumps(parsed, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            sniff_payload_bytes(data, "json", source_label=f"deepcad:{uid}")
            atomic_write_bytes(dest, data)
        items.append({
            "dataset": "deepcad",
            "item_id": f"dc_{_safe_id(uid)}",
            "license": "academic-onshape-terms",
            "fetch_mode": "hf_jsonl_uid",
            "source_ref": "TruongSinhAI/deepcad_prompt_json",
            "archive_member": uid,
            "row_index": row_idx,
            "sha256": _sha256_lf(data),
        })
    print(f"[DeepCAD] Selected {len(items)} items from {len(dedup)} unique test records.")
    return items


def _download_one_fcstd(rel: str, out_dir: Path) -> tuple[str, bytes] | None:
    encoded = urllib.request.quote(rel, safe="/")
    url = f"https://raw.githubusercontent.com/FreeCAD/FreeCAD-library/{FREECAD_LIB_COMMIT}/{encoded}"
    dest = out_dir / rel
    try:
        if dest.is_file() and dest.stat().st_size > 0:
            data = dest.read_bytes()
            sniff_payload_bytes(data, "fcstd", source_label=str(dest))
            return rel, data
        data = download_bytes(url, timeout=60.0)
        sniff_payload_bytes(data, "fcstd", source_label=url)
        atomic_write_bytes(dest, data)
        return rel, data
    except Exception:  # noqa: BLE001
        return None


def build_freecad_300() -> list[dict[str, Any]]:
    print(f"[FreeCAD-library] Querying tree at pinned commit {FREECAD_LIB_COMMIT[:10]}...")
    tree = json.loads(
        subprocess.check_output(
            ["gh", "api", f"repos/FreeCAD/FreeCAD-library/git/trees/{FREECAD_LIB_COMMIT}?recursive=1"],
            text=True,
        )
    )
    all_fcstd = [
        (x["path"], int(x.get("size") or 0))
        for x in tree["tree"]
        if x["type"] == "blob"
        and x["path"].lower().endswith(".fcstd")
        and 0 < int(x.get("size") or 0) <= 2_000_000
    ]
    preferred = [
        p for p, _ in all_fcstd
        if p.startswith(("Mechanical Parts/", "Fasteners/", "Parts/", "Profiles/", "Standard Parts/"))
    ]
    pool = sorted(preferred) if len(preferred) >= 400 else sorted(p for p, _ in all_fcstd)
    rng = random.Random(SEED + 1)
    candidates = rng.sample(pool, min(len(pool), 380))
    out_dir = CACHE_ROOT / "freecad_library" / FREECAD_LIB_COMMIT

    fetched: dict[str, bytes] = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(_download_one_fcstd, rel, out_dir): rel for rel in candidates}
        for fut in as_completed(futs):
            res = fut.result()
            if res is not None:
                fetched[res[0]] = res[1]

    ordered = [rel for rel in candidates if rel in fetched][:300]
    if len(ordered) < 300:
        raise RuntimeError(f"Only collected {len(ordered)}/300 FreeCAD-library items")
    items: list[dict[str, Any]] = []
    for idx, rel in enumerate(ordered, start=1):
        data = fetched[rel]
        items.append({
            "dataset": "freecad_library",
            "item_id": f"fc_{idx:03d}_{_safe_id(Path(rel).stem)[:20].lower()}",
            "license": "LGPL-2.1-or-CC-BY-3.0",
            "fetch_mode": "github_raw_pinned",
            "pinned_commit": FREECAD_LIB_COMMIT,
            "source_ref": rel,
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    items.sort(key=lambda x: x["item_id"])
    print(f"[FreeCAD-library] Collected {len(items)} items from pool={len(pool)}.")
    return items


def build_fusion_200() -> list[dict[str, Any]]:
    print(f"[Fusion360] Fetching 200 unique rows from {DEFAULT_HF_FUSION_REPO}/validation...")
    rng = random.Random(SEED + 2)
    offsets = sorted(rng.sample(range(0, 8200, 100), 5))
    rows: list[tuple[int, dict[str, Any]]] = []
    for off in offsets:
        url = (
            f"{HF_DATASETS_SERVER_ROWS_URL}?dataset={DEFAULT_HF_FUSION_REPO}"
            f"&config=default&split=validation&offset={off}&length=100"
        )
        raw = download_bytes(url, timeout=90.0)
        payload = json.loads(raw.decode("utf-8"))
        for r in payload.get("rows") or []:
            rows.append((int(r["row_idx"]), r["row"]))

    dedup: list[tuple[int, dict[str, Any]]] = []
    seen_uids: set[str] = set()
    for ridx, row in rows:
        uid = str(row.get("uid") or f"row_{ridx}")
        if uid not in seen_uids:
            seen_uids.add(uid)
            dedup.append((ridx, row))

    chosen = sorted(rng.sample(dedup, 200), key=lambda x: x[0])
    items: list[dict[str, Any]] = []
    out_dir = CACHE_ROOT / "fusion360_gallery"
    for ridx, row in chosen:
        uid = str(row.get("uid") or f"row_{ridx}")
        data = _normalize_hf_fusion_row(row)
        sniff_payload_bytes(data, "json", source_label=f"fusion:{uid}")
        item_id = f"f360_{_safe_id(uid)}"
        dest = out_dir / item_id / f"{_safe_id(uid)}.json"
        atomic_write_bytes(dest, data)
        items.append({
            "dataset": "fusion360_gallery",
            "item_id": item_id,
            "license": "CC-BY-NC-4.0",
            "fetch_mode": "hf_datasets_server_row",
            "source_ref": DEFAULT_HF_FUSION_REPO,
            "split": "validation",
            "row_index": ridx,
            "archive_member": f"{_safe_id(uid)}.json",
            "sha256": _sha256_lf(data),
        })
    print(f"[Fusion360] Collected {len(items)} items from {len(dedup)} sampled rows.")
    return items


def main() -> int:
    dc = build_deepcad_500()
    fc = build_freecad_300()
    f360 = build_fusion_200()
    manifest = {
        "manifest_schema": "crosscad-bench-manifest/1",
        "seed": SEED,
        "crosscad_ir_target": "1.4.2",
        "description": (
            "Stratified 1,000-model open-source benchmark manifest (seed=20261231): "
            "DeepCAD 500 + FreeCAD-library 300 (pinned commit) + Fusion 360 Gallery 200 (CC-BY-NC-4.0)."
        ),
        "items": dc + fc + f360,
    }
    OUT_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    OUT_MANIFEST.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Wrote {OUT_MANIFEST} with {len(manifest['items'])} total items.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
