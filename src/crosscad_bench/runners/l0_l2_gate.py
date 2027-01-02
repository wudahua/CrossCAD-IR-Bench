"""Offline L0 (`crosscad-ir` `verify_export`) and L2 (`freecad_mcp.crosscad.adapter`) gates."""

from __future__ import annotations

from collections import Counter
from typing import Any

import crosscad_ir as cx
import crosscad_ir.baseline as cx_baseline

SELF_HEAL_WARNING_CODES = frozenset(
    {
        "THICKEN_SIDE_OMITTED",
        "CROSSCAD_OFFSET_FACE_FLIPPED_FRAME_KEPT",
        "CROSSCAD_FLIPPED_FRAME_REVERSED_ALIGNED",
    }
)

_PURE_COORD_DATASETS = frozenset({"deepcad", "fusion360_gallery"})


def extract_sketch_intent_metrics(
    graph: dict[str, Any] | None,
    *,
    dataset: str,
    validation_warnings: list[dict[str, Any]] | None = None,
    validation_errors: list[dict[str, Any]] | None = None,
    design_intent_metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract normalized 2.0 sketch design intent metrics for one model record."""
    nodes = [
        n
        for n in ((graph or {}).get("nodes") or [])
        if isinstance(n, dict) and n.get("type") == "sketch"
    ]
    c_src = 0
    d_src = 0
    c_exp = 0
    d_exp = 0
    drop_ext = 0
    drop_unsup = 0
    has_summary = False
    for node in nodes:
        cs = node.get("constraints") if isinstance(node.get("constraints"), list) else []
        ds = node.get("dimensions") if isinstance(node.get("dimensions"), list) else []
        c_exp += len(cs)
        d_exp += len(ds)
        summary = node.get("intent_summary") if isinstance(node.get("intent_summary"), dict) else {}
        if summary:
            has_summary = True
        c_src += int(summary.get("source_constraint_count") or 0)
        d_src += int(summary.get("source_dimension_count") or 0)
        drop_ext += int(summary.get("dropped_external_relations") or 0)
        drop_unsup += int(summary.get("dropped_unsupported_anchors") or 0)

    warnings = list(validation_warnings or [])
    errors = list(validation_errors or [])
    all_issues = warnings + errors
    silent_unexported = sum(1 for w in all_issues if w.get("code") == "SKETCH_INTENT_UNEXPORTED")
    undeclared_fields = sum(1 for w in all_issues if w.get("code") == "UNDECLARED_VENDOR_FIELD")

    dm = design_intent_metrics if isinstance(design_intent_metrics, dict) else {}
    sketches_total = len(nodes) if nodes else int(dm.get("sketches_total") or 0)
    fully_defined = int(dm.get("fully_defined_sketches") or 0)
    c_ret = int(dm.get("constraints_retained") or 0)
    c_rb = int(dm.get("constraints_rolled_back") or 0)
    d_ret = int(dm.get("dimensions_retained") or 0)
    d_rb = int(dm.get("dimensions_rolled_back") or 0)
    aux_added = int(dm.get("auxiliary_added") or 0)
    drop_ext = max(drop_ext, int(dm.get("dropped_external_relations") or 0))
    drop_unsup = max(drop_unsup, int(dm.get("dropped_unsupported_anchors") or 0))
    c_src = max(c_src, int(dm.get("constraints_source") or 0))
    d_src = max(d_src, int(dm.get("dimensions_source") or 0))

    has_intent = (c_exp > 0) or (d_exp > 0)
    if dataset == "freecad_library":
        src_avail = True
    elif dataset in _PURE_COORD_DATASETS:
        src_avail = has_intent or has_summary
    else:
        src_avail = has_intent or has_summary

    return {
        "source_intent_available": bool(src_avail),
        "has_sketch_intent": bool(has_intent),
        "sketches_total": sketches_total,
        "fully_defined_sketches": fully_defined,
        "constraints_source": c_src,
        "constraints_exported": c_exp,
        "constraints_retained": c_ret,
        "constraints_rolled_back": c_rb,
        "dimensions_source": d_src,
        "dimensions_exported": d_exp,
        "dimensions_retained": d_ret,
        "dimensions_rolled_back": d_rb,
        "dropped_external_relations": drop_ext,
        "dropped_unsupported_anchors": drop_unsup,
        "auxiliary_added": aux_added,
        "silent_unexported_count": silent_unexported,
        "undeclared_vendor_field_count": undeclared_fields,
    }


def extract_profile15_metrics(graph: dict[str, Any] | None) -> dict[str, Any]:
    """Extract deterministic Profile 1.5.0 feature adoption counters for one model record."""
    g = graph if isinstance(graph, dict) else {}
    sv = str(g.get("schema_version") or "")
    nodes = [n for n in (g.get("nodes") or []) if isinstance(n, dict)]

    virtual_sharp_refs = 0
    edge_anchor_full_loop = 0
    edge_anchor_adjacent_normals = 0
    extrude_two_sided = 0
    extrude_draft_outer_cut = 0
    extrude_region_anchors = 0
    base_brep_nodes = 0

    for node in nodes:
        ntype = str(node.get("type") or "")
        if ntype == "sketch":
            for coll_key in ("constraints", "dimensions"):
                items = node.get(coll_key)
                if not isinstance(items, list):
                    continue
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    refs = item.get("refs")
                    if not isinstance(refs, list):
                        continue
                    for ref in refs:
                        if isinstance(ref, dict) and "virtual_sharp" in ref:
                            virtual_sharp_refs += 1
        elif ntype == "extrude":
            if (
                node.get("end2") is not None
                or node.get("depth2") is not None
                or node.get("thin_type") == "two_direction"
                or node.get("thin_thickness2") is not None
            ):
                extrude_two_sided += 1
            da = node.get("draft_angle")
            has_draft = isinstance(da, (int, float)) and not isinstance(da, bool) and float(da) > 0.0
            if has_draft or node.get("flip_side_to_cut") is True:
                extrude_draft_outer_cut += 1
            ra = node.get("region_anchors")
            if isinstance(ra, list) and len(ra) > 0:
                extrude_region_anchors += 1
        elif ntype == "base_brep":
            base_brep_nodes += 1

        edges = node.get("edges")
        if isinstance(edges, list):
            for edge in edges:
                if not isinstance(edge, dict):
                    continue
                if edge.get("full_loop") is True:
                    edge_anchor_full_loop += 1
                adj = edge.get("adjacent_normals")
                if isinstance(adj, list) and len(adj) > 0:
                    edge_anchor_adjacent_normals += 1

    return {
        "schema_version": sv,
        "is_schema_15": sv.startswith("crosscad-ir/1.5"),
        "virtual_sharp_refs": virtual_sharp_refs,
        "edge_anchor_full_loop": edge_anchor_full_loop,
        "edge_anchor_adjacent_normals": edge_anchor_adjacent_normals,
        "extrude_two_sided": extrude_two_sided,
        "extrude_draft_outer_cut": extrude_draft_outer_cut,
        "extrude_region_anchors": extrude_region_anchors,
        "base_brep_nodes": base_brep_nodes,
    }


def run_l0_gate(
    graph: dict[str, Any],
    *,
    profile: str | None = None,
    strict_intent: bool = True,
    strict_fields: bool = True,
) -> dict[str, Any]:
    """Run offline CrossCAD-IR L0 + strict `verify_export` gate."""
    if profile is None:
        sv = str((graph or {}).get("schema_version") or "")
        profile = "1.5" if sv.startswith("crosscad-ir/1.5") else "1.4"
    ve = cx.verify_export(
        graph,
        profile=profile,
        strict_intent=strict_intent,
        strict_fields=strict_fields,
    )
    rd = dict(ve.get("validation") or {})
    nodes = [n for n in (graph.get("nodes") or []) if isinstance(n, dict)]
    node_counts = dict(sorted(Counter(str(n.get("type", "unknown")) for n in nodes).items()))
    warnings = list(rd.get("warnings") or [])
    warning_codes = [str(w.get("code", "")) for w in warnings]
    self_heal_codes = sorted({c for c in warning_codes if c in SELF_HEAL_WARNING_CODES})
    output_kind = cx_baseline.infer_graph_output_kind(graph)

    errors = list(rd.get("errors") or [])
    ve_code = str(ve.get("code") or "OK")
    if not ve.get("ok") and not errors:
        if ve_code == "EXPORT_UNDECLARED_VENDOR_FIELD":
            vendor_ws = [w for w in warnings if w.get("code") == "UNDECLARED_VENDOR_FIELD"]
            first_msg = str((vendor_ws[0] if vendor_ws else {}).get("message") or "Undeclared vendor field detected.")
            errors.append({"code": "UNDECLARED_VENDOR_FIELD", "message": first_msg})
        elif ve_code == "EXPORT_SILENT_INTENT_LOSS":
            silent_ws = [w for w in warnings if w.get("code") == "SKETCH_INTENT_UNEXPORTED"]
            first_msg = str((silent_ws[0] if silent_ws else {}).get("message") or "Silent unexported sketch intent detected.")
            errors.append({"code": "SKETCH_INTENT_UNEXPORTED", "message": first_msg})
        else:
            errors.append(
                {
                    "code": ve_code,
                    "message": "; ".join(str(e) for e in (ve.get("errors") or [])),
                }
            )

    return {
        "ok": bool(ve.get("ok")),
        "verify_code": ve_code,
        "schema_version": rd.get("schema_version"),
        "profile_version": rd.get("profile_version"),
        "output_kind": output_kind,
        "node_types": node_counts,
        "errors": errors,
        "gaps": rd.get("gaps", []),
        "warnings": warnings,
        "self_heal_warnings": self_heal_codes,
        "intent_audit": ve.get("intent_audit") or {},
    }


def run_l2_gate(graph: dict[str, Any]) -> dict[str, Any]:
    """Run offline FreeCAD MCP L2 adapter check (`native_called` is always False)."""
    try:
        from freecad_mcp.crosscad.adapter import evaluate
    except ImportError as exc:
        return {
            "available": False,
            "ok": False,
            "accepted": False,
            "compiled": False,
            "native_called": False,
            "error": f"freecad-mcp optional extra not installed: {exc}",
            "codes": [],
            "gaps": [],
            "warnings": [],
        }
    res = evaluate(graph, level="L2")
    return {
        "available": True,
        "ok": bool(res.get("accepted") and res.get("compiled")),
        "accepted": bool(res.get("accepted")),
        "compiled": bool(res.get("compiled")),
        "native_called": bool(res.get("native_called", False)),
        "codes": list(res.get("codes") or []),
        "gaps": list(res.get("gaps") or []),
        "warnings": list(res.get("warnings") or []),
    }
