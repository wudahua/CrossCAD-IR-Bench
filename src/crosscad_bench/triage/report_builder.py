"""Deterministic zero-clock-drift report generator (SUMMARY.md & JSON sidecars)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from .classifier import (
    ALL_CATEGORIES,
    CAT_A,
    CAT_B,
    CAT_C,
    CAT_D,
    annotate_records,
    cluster_a_candidates,
    cluster_b_subreasons,
    cluster_c_subreasons,
    count_unsupported_feature_types,
)


def _pct(num: int, den: int) -> str:
    if den <= 0:
        return "0.00%"
    return f"{(100.0 * num / den):.2f}%"


def _rate(num: int, den: int) -> float:
    if den <= 0:
        return 0.0
    return round(num / den, 6)


_INTENT_SUM_KEYS = (
    "sketches_total",
    "fully_defined_sketches",
    "constraints_source",
    "constraints_exported",
    "constraints_retained",
    "constraints_rolled_back",
    "dimensions_source",
    "dimensions_exported",
    "dimensions_retained",
    "dimensions_rolled_back",
    "dropped_external_relations",
    "dropped_unsupported_anchors",
    "auxiliary_added",
    "silent_unexported_count",
    "undeclared_vendor_field_count",
)


def _empty_intent_bucket() -> dict[str, int]:
    return {"models_with_sketch_intent": 0, **{k: 0 for k in _INTENT_SUM_KEYS}}


_PROFILE15_COUNT_KEYS = (
    "virtual_sharp_refs",
    "edge_anchor_full_loop",
    "edge_anchor_adjacent_normals",
    "extrude_two_sided",
    "extrude_draft_outer_cut",
    "extrude_region_anchors",
    "base_brep_nodes",
)


def _aggregate_profile15_adoption(records: list[dict[str, Any]]) -> dict[str, Any]:
    out = {
        "models_schema_15": 0,
        "models_schema_15_s4_passed": 0,
        "models_with_virtual_sharp": 0,
        "virtual_sharp_refs": 0,
        "models_with_full_loop": 0,
        "edge_anchor_full_loop": 0,
        "models_with_adjacent_normals": 0,
        "edge_anchor_adjacent_normals": 0,
        "models_with_two_sided_extrude": 0,
        "extrude_two_sided": 0,
        "models_with_draft_outer_cut": 0,
        "extrude_draft_outer_cut": 0,
        "models_with_region_anchors": 0,
        "extrude_region_anchors": 0,
        "base_brep_nodes": 0,
    }
    for r in records:
        p15 = r.get("profile15_features")
        if not isinstance(p15, dict):
            continue
        if p15.get("is_schema_15"):
            out["models_schema_15"] += 1
            if r.get("s4_l3_reloaded_match"):
                out["models_schema_15_s4_passed"] += 1
        vs = int(p15.get("virtual_sharp_refs") or 0)
        fl = int(p15.get("edge_anchor_full_loop") or 0)
        an = int(p15.get("edge_anchor_adjacent_normals") or 0)
        ts = int(p15.get("extrude_two_sided") or 0)
        do = int(p15.get("extrude_draft_outer_cut") or 0)
        ra = int(p15.get("extrude_region_anchors") or 0)
        bb = int(p15.get("base_brep_nodes") or 0)
        if vs > 0:
            out["models_with_virtual_sharp"] += 1
        if fl > 0:
            out["models_with_full_loop"] += 1
        if an > 0:
            out["models_with_adjacent_normals"] += 1
        if ts > 0:
            out["models_with_two_sided_extrude"] += 1
        if do > 0:
            out["models_with_draft_outer_cut"] += 1
        if ra > 0:
            out["models_with_region_anchors"] += 1
        out["virtual_sharp_refs"] += vs
        out["edge_anchor_full_loop"] += fl
        out["edge_anchor_adjacent_normals"] += an
        out["extrude_two_sided"] += ts
        out["extrude_draft_outer_cut"] += do
        out["extrude_region_anchors"] += ra
        out["base_brep_nodes"] += bb
    return out


def _aggregate_sketch_intent_coverage(records: list[dict[str, Any]]) -> dict[str, Any]:
    totals = _empty_intent_bucket()
    by_ds: dict[str, dict[str, Any]] = {}
    for r in records:
        ds = str(r.get("dataset") or "unknown")
        b = by_ds.get(ds)
        if b is None:
            b = {
                "source_intent_available": (ds == "freecad_library"),
                **_empty_intent_bucket(),
            }
            by_ds[ds] = b
        si = r.get("sketch_intent")
        if not isinstance(si, dict):
            continue
        if si.get("source_intent_available"):
            b["source_intent_available"] = True
        if si.get("has_sketch_intent"):
            totals["models_with_sketch_intent"] += 1
            b["models_with_sketch_intent"] += 1
        for k in _INTENT_SUM_KEYS:
            val = int(si.get(k) or 0)
            totals[k] += val
            b[k] += val
    return {
        **totals,
        "by_dataset": {k: by_ds[k] for k in sorted(by_ds)},
    }


def build_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute deterministic 4-stage funnel metrics, dual denominators, and coverage."""
    annotated = sorted(
        annotate_records(records),
        key=lambda r: (str(r.get("dataset", "")), str(r.get("item_id", ""))),
    )
    total_raw = len(annotated)
    dirty_count = sum(1 for r in annotated if r["triage_category"] == CAT_D)
    total_clean = total_raw - dirty_count

    clean_records = [r for r in annotated if r["triage_category"] != CAT_D]
    stages = ("s1_transpiled", "s2_l0_valid", "s3_l2_compiled", "s4_l3_reloaded_match")
    funnel: dict[str, dict[str, Any]] = {}
    for st in stages:
        raw_pass = sum(1 for r in annotated if r.get(st))
        clean_pass = sum(1 for r in clean_records if r.get(st))
        funnel[st] = {
            "passed": raw_pass,
            "raw_total": total_raw,
            "raw_rate": _rate(raw_pass, total_raw),
            "clean_passed": clean_pass,
            "clean_total": total_clean,
            "clean_rate": _rate(clean_pass, total_clean),
        }

    cat_counter = Counter(r["triage_category"] for r in annotated)
    categories = {cat: int(cat_counter.get(cat, 0)) for cat in ALL_CATEGORIES}

    ds_counter: dict[str, dict[str, int]] = {}
    for r in annotated:
        ds = str(r.get("dataset") or "unknown")
        bucket = ds_counter.setdefault(ds, {"raw": 0, "clean": 0, "passed": 0})
        bucket["raw"] += 1
        if r["triage_category"] != CAT_D:
            bucket["clean"] += 1
        if r.get("s4_l3_reloaded_match"):
            bucket["passed"] += 1
    by_dataset = {k: ds_counter[k] for k in sorted(ds_counter)}

    node_totals: Counter[str] = Counter()
    node_pass: Counter[str] = Counter()
    self_heal_totals: Counter[str] = Counter()
    for r in annotated:
        nt = r.get("node_types") or {}
        if isinstance(nt, dict):
            for ntype, cnt in nt.items():
                node_totals[str(ntype)] += int(cnt)
                if r.get("s4_l3_reloaded_match"):
                    node_pass[str(ntype)] += int(cnt)
        for code in r.get("self_heal_warnings") or []:
            self_heal_totals[str(code)] += 1

    node_coverage = {
        ntype: {"total_occurrences": node_totals[ntype], "in_s4_pass_items": node_pass[ntype]}
        for ntype in sorted(node_totals)
    }
    self_heal = {k: self_heal_totals[k] for k in sorted(self_heal_totals)}

    referee_max_vals = [
        float(r["referee_max_mm"]) for r in annotated if r.get("referee_max_mm") is not None
    ]
    referee_stats = {
        "checked_items": len(referee_max_vals),
        "worst_symmetric_max_mm": round(max(referee_max_vals), 6) if referee_max_vals else None,
    }

    return {
        "report_schema": "crosscad-bench-summary/1",
        "totals": {
            "raw_total": total_raw,
            "dirty_excluded": dirty_count,
            "clean_total": total_clean,
        },
        "funnel": funnel,
        "categories": categories,
        "by_dataset": by_dataset,
        "node_coverage": node_coverage,
        "sketch_intent_coverage": _aggregate_sketch_intent_coverage(annotated),
        "profile15_adoption": _aggregate_profile15_adoption(annotated),
        "self_heal_warnings": self_heal,
        "occt_referee": referee_stats,
        "unsupported_feature_types": count_unsupported_feature_types(annotated, top_k=20),
        "b_transpiler_subreasons": cluster_b_subreasons(annotated, top_k=15),
        "c_adapter_subreasons": cluster_c_subreasons(annotated, top_k=15),
        "triage_A_candidates": cluster_a_candidates(annotated, top_k=10),
    }


def render_summary_markdown(summary: dict[str, Any]) -> str:
    """Render deterministic, zero-clock-drift Markdown report."""
    totals = summary["totals"]
    funnel = summary["funnel"]
    raw_t = totals["raw_total"]
    clean_t = totals["clean_total"]
    dirty_t = totals["dirty_excluded"]

    lines: list[str] = [
        "# CrossCAD-IR-Bench Summary Report",
        "",
        f"- **Schema**: `{summary['report_schema']}`",
        f"- **Total raw samples**: `{raw_t}` | **Excluded `D_dirty_source_data`**: `{dirty_t}` | **Effective clean denominator**: `{clean_t}`",
        "",
        "## Four-Stage Conversion Funnel",
        "",
        "| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |",
        "| --- | ---: | ---: | ---: |",
    ]
    stage_labels = (
        ("s1_transpiled", "`S1_transpiled`"),
        ("s2_l0_valid", "`S2_l0_valid`"),
        ("s3_l2_compiled", "`S3_l2_compiled`"),
        ("s4_l3_reloaded_match", "`S4_l3_reloaded_match`"),
    )
    for key, label in stage_labels:
        st = funnel[key]
        lines.append(
            f"| {label} | {st['passed']}/{raw_t} | {_pct(st['passed'], raw_t)} | "
            f"{st['clean_passed']}/{clean_t} ({_pct(st['clean_passed'], clean_t)}) |"
        )

    lines.extend([
        "",
        "## By Dataset",
        "",
        "| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for ds, info in summary["by_dataset"].items():
        lines.append(
            f"| `{ds}` | {info['raw']} | {info['clean']} | {info['passed']} | "
            f"{_pct(info['passed'], info['raw'])} | {_pct(info['passed'], info['clean'])} |"
        )

    lines.extend([
        "",
        "## Root-Cause Triage Breakdown",
        "",
        "| Category | Count | Share (Raw) |",
        "| --- | ---: | ---: |",
    ])
    for cat in ALL_CATEGORIES:
        cnt = summary["categories"][cat]
        lines.append(f"| `{cat}` | {cnt} | {_pct(cnt, raw_t)} |")

    ref = summary["occt_referee"]
    raw_worst = ref["worst_symmetric_max_mm"]
    if raw_worst is None:
        worst_mm = "N/A"
    elif raw_worst <= 1e-4:
        worst_mm = "< 0.0001 mm"
    elif raw_worst <= 1e-2:
        worst_mm = "< 0.01 mm"
    else:
        worst_mm = f"{raw_worst:.4f} mm"
    lines.extend([
        "",
        "## OCCT Neutral Referee Cross-Check",
        "",
        f"- **Checked items**: `{ref['checked_items']}`",
        f"- **Worst `symmetric_max_mm`**: `{worst_mm}`",
    ])

    lines.extend([
        "",
        "## Node Coverage",
        "",
        "| Node Type | Occurrences | In S4-Passed Items |",
        "| --- | ---: | ---: |",
    ])
    if summary["node_coverage"]:
        for ntype, info in summary["node_coverage"].items():
            lines.append(f"| `{ntype}` | {info['total_occurrences']} | {info['in_s4_pass_items']} |")
    else:
        lines.append("| *(none)* | 0 | 0 |")

    lines.extend([
        "",
        "## Sketch Design Intent Coverage (2.0)",
        "",
    ])
    sic = summary.get("sketch_intent_coverage") or {}
    sic_ds = sic.get("by_dataset") or {}
    if sic_ds:
        lines.extend([
            "| Dataset | `source_intent_available` | Models w/ Intent | Sketches (FD) | Constraints (Src→Exp→Ret / RB) | Dimensions (Src→Exp→Ret / RB) | Drop Ext | Drop Unsup | Silent Unexp | Undecl Field |",
            "| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for ds, info in sic_ds.items():
            lines.append(
                f"| `{ds}` | `{str(bool(info.get('source_intent_available'))).lower()}` | "
                f"{info.get('models_with_sketch_intent', 0)} | "
                f"{info.get('sketches_total', 0)} ({info.get('fully_defined_sketches', 0)}) | "
                f"{info.get('constraints_source', 0)}→{info.get('constraints_exported', 0)}→"
                f"{info.get('constraints_retained', 0)} / {info.get('constraints_rolled_back', 0)} | "
                f"{info.get('dimensions_source', 0)}→{info.get('dimensions_exported', 0)}→"
                f"{info.get('dimensions_retained', 0)} / {info.get('dimensions_rolled_back', 0)} | "
                f"{info.get('dropped_external_relations', 0)} | "
                f"{info.get('dropped_unsupported_anchors', 0)} | "
                f"{info.get('silent_unexported_count', 0)} | "
                f"{info.get('undeclared_vendor_field_count', 0)} |"
            )
    else:
        lines.append("No sketch design intent telemetry recorded in this run.")

    p15 = summary.get("profile15_adoption") or {}
    if p15.get("models_schema_15", 0) > 0 or any(int(p15.get(k) or 0) > 0 for k in _PROFILE15_COUNT_KEYS):
        lines.extend([
            "",
            "## Profile 1.5.0 Feature Adoption",
            "",
            "| Feature | Models | Count / Nodes |",
            "| --- | ---: | ---: |",
            f"| `crosscad-ir/1.5` schema (`S4` passed) | {p15.get('models_schema_15', 0)} ({p15.get('models_schema_15_s4_passed', 0)}) | {p15.get('models_schema_15', 0)} |",
            f"| `P0-3` `virtual_sharp` refs | {p15.get('models_with_virtual_sharp', 0)} | {p15.get('virtual_sharp_refs', 0)} |",
            f"| `P0-4` `edgeAnchor.full_loop` | {p15.get('models_with_full_loop', 0)} | {p15.get('edge_anchor_full_loop', 0)} |",
            f"| `P0-4` `edgeAnchor.adjacent_normals` | {p15.get('models_with_adjacent_normals', 0)} | {p15.get('edge_anchor_adjacent_normals', 0)} |",
            f"| `P0-1b` two-sided / two-dir thin extrude | {p15.get('models_with_two_sided_extrude', 0)} | {p15.get('extrude_two_sided', 0)} |",
            f"| `P0-1a` draft / outer cut extrude | {p15.get('models_with_draft_outer_cut', 0)} | {p15.get('extrude_draft_outer_cut', 0)} |",
            f"| `P0-2` 2D `region_anchors` extrude | {p15.get('models_with_region_anchors', 0)} | {p15.get('extrude_region_anchors', 0)} |",
            f"| `P1-3` `base_brep` nodes | — | {p15.get('base_brep_nodes', 0)} |",
        ])

    if summary["self_heal_warnings"]:
        lines.extend(["", "## `self_heal_check` Warnings", ""])
        for code, cnt in summary["self_heal_warnings"].items():
            lines.append(f"- `{code}`: `{cnt}`")

    lines.extend(["", f"## `{CAT_B}` Failure Sub-Reason Breakdown", ""])
    b_subs = summary.get("b_transpiler_subreasons") or []
    if b_subs:
        lines.append("| Error Code | Dataset | Count | Sample Item IDs |")
        lines.append("| --- | --- | ---: | --- |")
        for b in b_subs:
            ids = ", ".join(f"`{i}`" for i in b["sample_item_ids"])
            lines.append(f"| `{b['error_code']}` | `{b['dataset']}` | {b['count']} | {ids} |")
    else:
        lines.append(f"No `{CAT_B}` failures recorded in this run.")

    lines.extend(["", f"## `{CAT_C}` Failure Sub-Reason Breakdown", ""])
    c_subs = summary.get("c_adapter_subreasons") or []
    if c_subs:
        lines.append("| Error Code | Dataset | Count | Sample Item IDs |")
        lines.append("| --- | --- | ---: | --- |")
        for c in c_subs:
            ids = ", ".join(f"`{i}`" for i in c["sample_item_ids"])
            lines.append(f"| `{c['error_code']}` | `{c['dataset']}` | {c['count']} | {ids} |")
    else:
        lines.append(f"No `{CAT_C}` failures recorded in this run.")

    unsupported = summary.get("unsupported_feature_types") or []
    if unsupported:
        lines.extend([
            "",
            "## Unsupported Feature Tree Types (`FreeCAD-library`)",
            "",
            "| FreeCAD `TypeId` | Records Mentioning | Share of Flagged |",
            "| --- | ---: | ---: |",
        ])
        for row in unsupported:
            lines.append(f"| `{row['type_id']}` | {row['count']} | {row['share_of_flagged'] * 100.0:.2f}% |")

    lines.extend(["", f"## Top `{CAT_A}` Candidates (for `RFC-004`)", ""])
    cands = summary["triage_A_candidates"]
    if cands:
        lines.append("| Error Code | Dataset | Count | Sample Item IDs |")
        lines.append("| --- | --- | ---: | --- |")
        for c in cands:
            ids = ", ".join(f"`{i}`" for i in c["sample_item_ids"])
            lines.append(f"| `{c['error_code']}` | `{c['dataset']}` | {c['count']} | {ids} |")
    else:
        lines.append("No `A_protocol_semantic` gaps recorded in this run.")

    lines.append("")
    return "\n".join(lines)


def write_report_bundle(
    records: list[dict[str, Any]],
    *,
    out_md: Path | None = None,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Write deterministic Markdown and optional JSON sidecar artifacts (UTF-8, LF)."""
    summary = build_summary(records)
    md = render_summary_markdown(summary)
    if out_md is not None:
        md_p = Path(out_md)
        md_p.parent.mkdir(parents=True, exist_ok=True)
        md_p.write_text(md, encoding="utf-8", newline="\n")
    if out_dir is not None:
        d = Path(out_dir)
        d.mkdir(parents=True, exist_ok=True)
        (d / "SUMMARY.md").write_text(md, encoding="utf-8", newline="\n")
        (d / "summary.json").write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        (d / "node_coverage.json").write_text(
            json.dumps(summary["node_coverage"], indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        (d / "triage_A_candidates.json").write_text(
            json.dumps(summary["triage_A_candidates"], indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    return summary
