"""Command-line interface for CrossCAD-IR-Bench (`crosscad-bench`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .datasets import FetchError, fetch_manifest_items
from .manifest import load_manifest, slice_shard
from .referee import run_occt_referee
from .runners import run_isolated_l3
from .transpilers import (
    TranspilerError,
    run_fcstd_roundtrip,
    transpile_deepcad,
    transpile_fusion360,
)
from .triage import annotate_records, classify_record, write_report_bundle


def _load_jsonl(paths: list[Path]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for p in paths:
        for line in p.read_text(encoding="utf-8-sig").splitlines():
            s = line.strip()
            if s:
                records.append(json.loads(s))
    return records


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in records)
    path.write_text((text + "\n") if text else "", encoding="utf-8", newline="\n")


def _cmd_fetch(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)
    try:
        resolved = fetch_manifest_items(
            manifest,
            manifest_dir=manifest_path.parent,
            cache_dir=Path(args.cache_dir),
            dataset_filter=args.dataset,
            shard_index=args.shard_index,
            shard_total=args.shard_total,
            local_archive_dir=Path(args.local_archive_dir) if args.local_archive_dir else None,
            mirror_url=args.mirror_url,
            timeout=args.timeout,
        )
    except FetchError as exc:
        print(json.dumps({"ok": False, "error_code": exc.code, "error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps({"ok": True, "fetched": len(resolved)}, sort_keys=True))
    return 0


def _cmd_transpile(args: argparse.Namespace) -> int:
    src = Path(args.input)
    if args.source == "deepcad":
        raw = json.loads(src.read_text(encoding="utf-8-sig"))
        graph, meta = transpile_deepcad(raw, scale_to_m=args.scale_to_m or 0.1)
    elif args.source == "fusion360_gallery":
        raw = json.loads(src.read_text(encoding="utf-8-sig"))
        graph, meta = transpile_fusion360(raw, scale_to_m=args.scale_to_m or 0.01)
    else:
        res = run_fcstd_roundtrip(src, timeout=args.timeout)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("compare", {}).get("verdict", "").startswith("PASS") else 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(graph, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps({"ok": True, "out": str(out_path), "meta": meta}, sort_keys=True))
    return 0


def _run_one_item(
    item: dict[str, Any],
    src_path: Path,
    *,
    timeout: float,
    with_referee: bool,
    referee_samples: int,
) -> dict[str, Any]:
    item_id = item["item_id"]
    dataset = item["dataset"]
    default_fmt = (
        "deepcad"
        if dataset == "deepcad"
        else "fusion360_gallery"
        if dataset == "fusion360_gallery"
        else "fcstd"
        if dataset == "freecad_library"
        else "ir14"
    )
    source_format = item.get("source_format") or default_fmt

    if dataset == "freecad_library" or source_format == "fcstd":
        try:
            rt = run_fcstd_roundtrip(src_path, timeout=timeout)
        except TranspilerError as exc:
            sketch_intent = None
            if exc.subcode in ("EXPORT_SILENT_INTENT_LOSS", "SKETCH_INTENT_UNEXPORTED"):
                sketch_intent = {
                    "source_intent_available": True,
                    "has_sketch_intent": False,
                    "silent_unexported_count": 1,
                }
            elif exc.subcode in ("EXPORT_UNDECLARED_VENDOR_FIELD", "UNDECLARED_VENDOR_FIELD"):
                sketch_intent = {
                    "source_intent_available": True,
                    "has_sketch_intent": False,
                    "undeclared_vendor_field_count": 1,
                }
            rec = {
                "item_id": item_id,
                "dataset": dataset,
                "s1_transpiled": False,
                "s2_l0_valid": False,
                "s3_l2_compiled": False,
                "s4_l3_reloaded_match": False,
                "error_stage": "S1_transpile",
                "error_code": exc.subcode,
                "error_detail": exc.message,
                "unsupported_types": exc.unsupported_types,
            }
            if sketch_intent is not None:
                rec["sketch_intent"] = sketch_intent
            rec["triage_category"] = classify_record(rec)
            return rec
        except Exception as exc:  # noqa: BLE001
            rec = {
                "item_id": item_id,
                "dataset": dataset,
                "s1_transpiled": False,
                "s2_l0_valid": False,
                "s3_l2_compiled": False,
                "s4_l3_reloaded_match": False,
                "error_stage": "S1_transpile",
                "error_code": "fcstd_roundtrip_exception",
                "error_detail": str(exc)[:300],
            }
            rec["triage_category"] = classify_record(rec)
            return rec
        cmp_v = (rt.get("compare") or {}).get("verdict")
        ok_s4 = bool(cmp_v and str(cmp_v).startswith("PASS"))
        rec = {
            "item_id": item_id,
            "dataset": dataset,
            "s1_transpiled": True,
            "s2_l0_valid": bool(rt["l0"].get("ok")),
            "s3_l2_compiled": bool((rt.get("l2") or {}).get("ok")),
            "s4_l3_reloaded_match": ok_s4,
            "output_kind": rt.get("output_kind"),
            "node_types": rt.get("node_types") or {},
            "sketch_intent": rt.get("sketch_intent") or {},
            "profile15_features": rt.get("profile15_features") or {},
            "l3_verdict": cmp_v,
            "error_stage": rt.get("error_stage"),
            "error_code": rt.get("error_code"),
            "error_detail": rt.get("error_detail"),
        }
        rec["triage_category"] = classify_record(rec)
        return rec

    try:
        raw = json.loads(src_path.read_text(encoding="utf-8-sig"))
        if source_format == "deepcad":
            graph, _meta = transpile_deepcad(raw)
        elif source_format == "fusion360_gallery":
            graph, _meta = transpile_fusion360(raw)
        else:
            graph = raw
    except TranspilerError as exc:
        rec = {
            "item_id": item_id,
            "dataset": dataset,
            "s1_transpiled": False,
            "s2_l0_valid": False,
            "s3_l2_compiled": False,
            "s4_l3_reloaded_match": False,
            "error_stage": "S1_transpile",
            "error_code": exc.subcode,
            "error_detail": exc.message,
        }
        rec["triage_category"] = classify_record(rec)
        return rec
    except Exception as exc:  # noqa: BLE001
        rec = {
            "item_id": item_id,
            "dataset": dataset,
            "s1_transpiled": False,
            "s2_l0_valid": False,
            "s3_l2_compiled": False,
            "s4_l3_reloaded_match": False,
            "error_stage": "S1_transpile",
            "error_code": "transpile_exception",
            "error_detail": str(exc)[:300],
        }
        rec["triage_category"] = classify_record(rec)
        return rec

    rec = run_isolated_l3(
        graph,
        item_id=item_id,
        dataset=dataset,
        timeout=timeout,
        with_referee=with_referee,
        referee_samples=referee_samples,
    )
    rec["triage_category"] = classify_record(rec)
    return rec


def _cmd_run_headless(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)
    selected = slice_shard(
        manifest["items"],
        shard_index=args.shard_index,
        shard_total=args.shard_total,
        dataset_filter=args.dataset,
    )
    try:
        resolved = fetch_manifest_items(
            manifest,
            manifest_dir=manifest_path.parent,
            cache_dir=Path(args.cache_dir),
            dataset_filter=args.dataset,
            shard_index=args.shard_index,
            shard_total=args.shard_total,
            local_archive_dir=Path(args.local_archive_dir) if args.local_archive_dir else None,
            mirror_url=args.mirror_url,
            timeout=args.timeout,
        )
    except FetchError as exc:
        records = []
        for item in selected:
            r = {
                "item_id": item["item_id"],
                "dataset": item["dataset"],
                "s1_transpiled": False,
                "s2_l0_valid": False,
                "s3_l2_compiled": False,
                "s4_l3_reloaded_match": False,
                "error_stage": "S0_fetch",
                "error_code": exc.code,
                "error_detail": str(exc),
            }
            r["triage_category"] = classify_record(r)
            records.append(r)
        _write_jsonl(Path(args.out), records)
        print(json.dumps({"ok": False, "error_code": exc.code, "error": str(exc)}), file=sys.stderr)
        return 2

    results: list[dict[str, Any]] = []
    for item in selected:
        src_path = resolved[item["item_id"]]
        rec = _run_one_item(
            item,
            src_path,
            timeout=args.timeout,
            with_referee=bool(args.with_referee),
            referee_samples=args.referee_samples,
        )
        results.append(rec)

    _write_jsonl(Path(args.out), results)
    passed = sum(1 for r in results if r.get("s4_l3_reloaded_match"))
    print(json.dumps({"ok": True, "total": len(results), "s4_passed": passed, "out": args.out}, sort_keys=True))
    return 0 if passed == len(results) else 1


def _cmd_occt_referee(args: argparse.Namespace) -> int:
    res = run_occt_referee(
        Path(args.ref),
        Path(args.test),
        samples=args.samples,
        seam_check=bool(args.seam_check),
        seam_stations=args.seam_stations,
        timeout=args.timeout,
    )
    rendered = json.dumps(res, indent=2, sort_keys=True) + "\n"
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        print(rendered, end="")
    return 0 if res.get("ok") else 1


def _cmd_triage(args: argparse.Namespace) -> int:
    records = _load_jsonl([Path(p) for p in args.input])
    annotated = annotate_records(records)
    if args.out:
        _write_jsonl(Path(args.out), annotated)
    counts: dict[str, int] = {}
    for r in annotated:
        cat = r["triage_category"]
        counts[cat] = counts.get(cat, 0) + 1
    print(json.dumps({"total": len(annotated), "categories": dict(sorted(counts.items()))}, indent=2, sort_keys=True))
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    records = _load_jsonl([Path(p) for p in args.input])
    summary = write_report_bundle(
        records,
        out_md=Path(args.out_md) if args.out_md else None,
        out_dir=Path(args.out_dir) if args.out_dir else None,
    )
    print(json.dumps({"ok": True, "totals": summary["totals"]}, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="crosscad-bench",
        description="CrossCAD-IR-Bench: headless CAD benchmark & neutral OCCT referee CLI",
    )
    ap.add_argument("--version", action="version", version=f"crosscad-bench {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_fetch = sub.add_parser("fetch", help="Fetch manifest items into .cache/datasets/")
    p_fetch.add_argument("--manifest", required=True)
    p_fetch.add_argument("--cache-dir", default=".cache/datasets")
    p_fetch.add_argument("--dataset", default="all")
    p_fetch.add_argument("--shard-index", type=int, default=0)
    p_fetch.add_argument("--shard-total", type=int, default=1)
    p_fetch.add_argument("--local-archive-dir", default=None)
    p_fetch.add_argument("--mirror-url", default=None)
    p_fetch.add_argument("--timeout", type=float, default=60.0)
    p_fetch.set_defaults(fn=_cmd_fetch)

    p_tr = sub.add_parser("transpile", help="Transpile a source model into crosscad-ir/1.4")
    p_tr.add_argument("--source", required=True, choices=["deepcad", "fusion360_gallery", "fcstd"])
    p_tr.add_argument("--input", required=True)
    p_tr.add_argument("--out", default=None)
    p_tr.add_argument("--scale-to-m", type=float, default=None)
    p_tr.add_argument("--timeout", type=float, default=45.0)
    p_tr.set_defaults(fn=_cmd_transpile)

    p_run = sub.add_parser("run-headless", help="Run 4-stage headless pipeline on a manifest shard")
    p_run.add_argument("--manifest", required=True)
    p_run.add_argument("--out", required=True)
    p_run.add_argument("--cache-dir", default=".cache/datasets")
    p_run.add_argument("--dataset", default="all")
    p_run.add_argument("--shard-index", type=int, default=0)
    p_run.add_argument("--shard-total", type=int, default=1)
    p_run.add_argument("--local-archive-dir", default=None)
    p_run.add_argument("--mirror-url", default=None)
    p_run.add_argument("--timeout", type=float, default=45.0)
    p_run.add_argument("--with-referee", action="store_true")
    p_run.add_argument("--referee-samples", type=int, default=256)
    p_run.set_defaults(fn=_cmd_run_headless)

    p_ref = sub.add_parser("occt-referee", help="Compare two STEP/BREP/FCStd files via OCCT")
    p_ref.add_argument("--ref", required=True)
    p_ref.add_argument("--test", required=True)
    p_ref.add_argument("--samples", type=int, default=1024)
    p_ref.add_argument("--seam-check", action="store_true")
    p_ref.add_argument("--seam-stations", type=int, default=16)
    p_ref.add_argument("--timeout", type=float, default=60.0)
    p_ref.add_argument("--out", default=None)
    p_ref.set_defaults(fn=_cmd_occt_referee)

    p_tri = sub.add_parser("triage", help="Classify JSONL benchmark results into 4 root-cause buckets")
    p_tri.add_argument("--input", nargs="+", required=True)
    p_tri.add_argument("--out", default=None)
    p_tri.set_defaults(fn=_cmd_triage)

    p_rep = sub.add_parser("report", help="Generate deterministic zero-clock-drift reports")
    p_rep.add_argument("--input", nargs="+", required=True)
    p_rep.add_argument("--out-md", default=None)
    p_rep.add_argument("--out-dir", default=None)
    p_rep.set_defaults(fn=_cmd_report)

    args = ap.parse_args(argv)
    return int(args.fn(args))


if __name__ == "__main__":
    raise SystemExit(main())
