"""Offline L0 (`crosscad-ir`) and L2 (`freecad_mcp.crosscad.adapter`) gates."""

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


def run_l0_gate(graph: dict[str, Any], *, profile: str = "1.4") -> dict[str, Any]:
    """Run offline CrossCAD-IR L0 validation and summarize node types and warnings."""
    rep = cx.validate(graph, profile=profile)
    rd = rep.to_dict()
    nodes = [n for n in (graph.get("nodes") or []) if isinstance(n, dict)]
    node_counts = dict(sorted(Counter(str(n.get("type", "unknown")) for n in nodes).items()))
    warning_codes = [str(w.get("code", "")) for w in rd.get("warnings", [])]
    self_heal_codes = sorted({c for c in warning_codes if c in SELF_HEAL_WARNING_CODES})
    output_kind = cx_baseline.infer_graph_output_kind(graph)
    return {
        "ok": bool(rd.get("ok")),
        "schema_version": rd.get("schema_version"),
        "profile_version": rd.get("profile_version"),
        "output_kind": output_kind,
        "node_types": node_counts,
        "errors": rd.get("errors", []),
        "gaps": rd.get("gaps", []),
        "warnings": rd.get("warnings", []),
        "self_heal_warnings": self_heal_codes,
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
