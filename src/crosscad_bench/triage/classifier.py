"""4-bucket root-cause failure classifier (strictly separates infra & dirty source data)."""

from __future__ import annotations

from collections import Counter
from typing import Any

CAT_PASS = "PASS"
CAT_A = "A_protocol_semantic"
CAT_B = "B_transpiler_or_exporter"
CAT_C = "C_adapter_or_kernel"
CAT_D = "D_dirty_source_data"
CAT_INFRA = "INFRA_FETCH_ERROR"

ALL_CATEGORIES = (CAT_PASS, CAT_A, CAT_B, CAT_C, CAT_D, CAT_INFRA)

_INFRA_CODES = frozenset(
    {
        "FETCH_RATE_LIMITED",
        "FETCH_FAILED",
        "FETCH_CHECKSUM_MISMATCH",
        "FREECAD_NOT_FOUND",
        "FREECAD_MCP_MISSING",
    }
)

_PROTOCOL_GAP_CODES = frozenset(
    {
        "two_sides_asymmetric_extrude",
        "multi_region_subloop",
        "elliptical_arc_primitive",
        "tapered_extrude_draft_coupling",
    }
)

_DIRTY_SOURCE_CODES = frozenset(
    {
        "dead_brep_only",
        "GAP_BREP_ONLY_NO_FEATURE_TREE",
        "degenerate_primitive",
        "degenerate_frame",
        "empty_sketch",
        "empty_extrude_profiles",
        "zero_extrude_depth",
        "incomplete_arc",
        "missing_sequence",
        "missing_timeline",
        "dangling_entity_ref",
        "dangling_sketch_ref",
        "no_extrude_features",
        "empty_fcstd",
        "fcstd_open_failed",
        "missing_fcstd",
        "invalid_json_root",
    }
)


def classify_record(record: dict[str, Any]) -> str:
    """Assign a single benchmark result record to its exact root-cause bucket."""
    explicit = record.get("triage_category")
    if explicit in ALL_CATEGORIES:
        return str(explicit)

    code = str(record.get("error_code") or "").strip()
    stage = str(record.get("error_stage") or "").strip()

    if code in _INFRA_CODES or code.startswith("FETCH_") or stage == "S0_fetch":
        return CAT_INFRA

    if (
        record.get("s1_transpiled")
        and record.get("s2_l0_valid")
        and record.get("s3_l2_compiled")
        and record.get("s4_l3_reloaded_match")
    ):
        return CAT_PASS

    if code in _DIRTY_SOURCE_CODES:
        return CAT_D

    if code in _PROTOCOL_GAP_CODES or code.startswith("fcstd_protocol_gap:"):
        return CAT_A

    if stage == "S1_transpile":
        return CAT_B

    if stage == "S2_l0":
        return CAT_B

    if stage in ("S3_l2", "S4_l3", "S4_referee"):
        return CAT_C

    if not record.get("s1_transpiled"):
        return CAT_B
    if not record.get("s2_l0_valid"):
        return CAT_B
    return CAT_C


def annotate_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return copies of records with deterministic `triage_category` populated."""
    out = []
    for rec in records:
        copied = dict(rec)
        copied["triage_category"] = classify_record(copied)
        out.append(copied)
    return out


def cluster_a_candidates(records: list[dict[str, Any]], *, top_k: int = 10) -> list[dict[str, Any]]:
    """Cluster top-K `A_protocol_semantic` gaps by `(error_code, dataset)`."""
    counts: Counter[tuple[str, str]] = Counter()
    examples: dict[tuple[str, str], list[str]] = {}
    for rec in records:
        cat = classify_record(rec)
        if cat != CAT_A:
            continue
        code = str(rec.get("error_code") or "UNKNOWN_PROTOCOL_GAP")
        dataset = str(rec.get("dataset") or "unknown")
        key = (code, dataset)
        counts[key] += 1
        examples.setdefault(key, []).append(str(rec.get("item_id") or ""))

    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))[:top_k]
    return [
        {
            "error_code": code,
            "dataset": dataset,
            "count": count,
            "sample_item_ids": sorted(examples[(code, dataset)])[:5],
        }
        for (code, dataset), count in ranked
    ]


def count_unsupported_feature_types(records: list[dict[str, Any]], *, top_k: int = 20) -> list[dict[str, Any]]:
    """Aggregate `unsupported_types` reported by `GAP_UNSUPPORTED_FEATURE_TREE` diagnostics."""
    counts: Counter[str] = Counter()
    total_flagged = 0
    for rec in records:
        utypes = rec.get("unsupported_types") or []
        if not utypes:
            continue
        total_flagged += 1
        for ut in sorted({str(t) for t in utypes if str(t).strip()}):
            counts[ut] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
    return [
        {
            "type_id": type_id,
            "count": count,
            "share_of_flagged": round(count / total_flagged, 6) if total_flagged > 0 else 0.0,
        }
        for type_id, count in ranked
    ]


def cluster_b_subreasons(records: list[dict[str, Any]], *, top_k: int = 15) -> list[dict[str, Any]]:
    """Cluster top-K `B_transpiler_or_exporter` failure sub-reasons by `(error_code, dataset)`."""
    counts: Counter[tuple[str, str]] = Counter()
    examples: dict[tuple[str, str], list[str]] = {}
    for rec in records:
        if classify_record(rec) != CAT_B:
            continue
        code = str(rec.get("error_code") or "UNKNOWN_EXPORT_ERROR")
        dataset = str(rec.get("dataset") or "unknown")
        key = (code, dataset)
        counts[key] += 1
        examples.setdefault(key, []).append(str(rec.get("item_id") or ""))

    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))[:top_k]
    return [
        {
            "error_code": code,
            "dataset": dataset,
            "count": count,
            "sample_item_ids": sorted(examples[(code, dataset)])[:5],
        }
        for (code, dataset), count in ranked
    ]


def cluster_c_subreasons(records: list[dict[str, Any]], *, top_k: int = 15) -> list[dict[str, Any]]:
    """Cluster top-K `C_adapter_or_kernel` failure sub-reasons by `(error_code, dataset)`."""
    counts: Counter[tuple[str, str]] = Counter()
    examples: dict[tuple[str, str], list[str]] = {}
    for rec in records:
        if classify_record(rec) != CAT_C:
            continue
        code = str(rec.get("error_code") or "UNKNOWN_KERNEL_ERROR")
        dataset = str(rec.get("dataset") or "unknown")
        key = (code, dataset)
        counts[key] += 1
        examples.setdefault(key, []).append(str(rec.get("item_id") or ""))

    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))[:top_k]
    return [
        {
            "error_code": code,
            "dataset": dataset,
            "count": count,
            "sample_item_ids": sorted(examples[(code, dataset)])[:5],
        }
        for (code, dataset), count in ranked
    ]


def count_unsupported_feature_types(records: list[dict[str, Any]], *, top_k: int = 20) -> list[dict[str, Any]]:
    """Aggregate `unsupported_types` reported by `GAP_UNSUPPORTED_FEATURE_TREE` diagnostics."""
    counts: Counter[str] = Counter()
    total_flagged = 0
    for rec in records:
        utypes = rec.get("unsupported_types") or []
        if not utypes:
            continue
        total_flagged += 1
        for ut in sorted({str(t) for t in utypes if str(t).strip()}):
            counts[ut] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
    return [
        {
            "type_id": type_id,
            "count": count,
            "share_of_flagged": round(count / total_flagged, 6) if total_flagged > 0 else 0.0,
        }
        for type_id, count in ranked
    ]
