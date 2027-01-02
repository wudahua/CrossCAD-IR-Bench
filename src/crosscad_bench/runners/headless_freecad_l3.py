"""Isolated headless FreeCAD L3 runner with timeout & crash containment."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import crosscad_ir.baseline as cx_baseline

from ..referee.occt_referee import resolve_freecadcmd, run_occt_referee
from .l0_l2_gate import extract_profile15_metrics, extract_sketch_intent_metrics, run_l0_gate, run_l2_gate

_EXPORT_STEP_SCRIPT = r"""
import sys, FreeCAD, Part
fcstd_in, step_out = sys.argv[-2], sys.argv[-1]
doc = FreeCAD.openDocument(fcstd_in)
try:
    objs = []
    meta_name = doc.Meta.get("crosscad_result_object") if hasattr(doc, "Meta") else None
    if meta_name:
        target = doc.getObject(meta_name)
        if target is not None and hasattr(target, "Shape") and not target.Shape.isNull():
            objs.append(target)
    if not objs:
        for o in doc.Objects:
            if o.TypeId.startswith(("Sketcher::", "PartDesign::Plane", "PartDesign::Line", "PartDesign::Point", "App::Origin", "App::Line", "App::Plane")):
                continue
            if hasattr(o, "Shape") and not o.Shape.isNull():
                if o.TypeId.startswith("PartDesign::") and o.TypeId != "PartDesign::Body":
                    continue
                vis = True
                try:
                    if hasattr(o, "InList") and any(p.TypeId == "PartDesign::Body" for p in o.InList):
                        vis = False
                except Exception:
                    pass
                if vis:
                    objs.append(o)
    if not objs:
        objs = [o for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull() and o.TypeId != "Sketcher::SketchObject"]
    Part.export(objs, step_out)
finally:
    FreeCAD.closeDocument(doc.Name)
"""

_OPEN_SHEET_CENTROID_SCRIPT = r"""
import json, sys, FreeCAD
fcstd_in, out_json = sys.argv[-2], sys.argv[-1]
doc = FreeCAD.openDocument(fcstd_in)
try:
    objs = []
    meta_name = doc.Meta.get("crosscad_result_object") if hasattr(doc, "Meta") else None
    if meta_name:
        target = doc.getObject(meta_name)
        if target is not None and hasattr(target, "Shape") and not target.Shape.isNull():
            objs.append(target)
    if not objs:
        objs = [
            o for o in doc.Objects
            if hasattr(o, "Shape") and not o.Shape.isNull()
            and not o.TypeId.startswith(("Sketcher::", "App::Origin", "App::Line", "App::Plane"))
        ]
    total_area = 0.0
    wx = wy = wz = 0.0
    for o in objs:
        for f in o.Shape.Faces:
            fa = float(f.Area)
            if fa > 1e-12:
                fc = f.CenterOfMass
                wx += fc.x * fa
                wy += fc.y * fa
                wz += fc.z * fa
                total_area += fa
    centroid = [wx / total_area * 1e-3, wy / total_area * 1e-3, wz / total_area * 1e-3] if total_area > 0.0 else None
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump({"area_centroid_m": centroid}, fh)
finally:
    FreeCAD.closeDocument(doc.Name)
"""


def _measure_open_sheet_centroid_m(fcstd_path: Path, cmd: list[str], timeout: float) -> list[float] | None:
    with tempfile.TemporaryDirectory(prefix="fc_cent_") as td:
        script = Path(td) / "centroid.py"
        out_json = Path(td) / "centroid.json"
        script.write_text(_OPEN_SHEET_CENTROID_SCRIPT, encoding="utf-8")
        proc = subprocess.run(
            [*cmd, str(script), str(fcstd_path), str(out_json)],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0 or not out_json.is_file():
            return None
        data = json.loads(out_json.read_text(encoding="utf-8"))
        val = data.get("area_centroid_m")
        return val if isinstance(val, list) and len(val) == 3 else None


def _export_fcstd_to_step(fcstd_path: Path, step_path: Path, cmd: list[str], timeout: float) -> bool:
    with tempfile.TemporaryDirectory(prefix="fc_step_") as td:
        script = Path(td) / "export_step.py"
        script.write_text(_EXPORT_STEP_SCRIPT, encoding="utf-8")
        proc = subprocess.run(
            [*cmd, str(script), str(fcstd_path), str(step_path)],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode == 0 and step_path.is_file() and step_path.stat().st_size > 0


def _sanitize_detail(text: str, limit: int = 400) -> str:
    """Trim traceback noise and avoid leaking absolute local paths in reports."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    tail = " | ".join(lines[-3:]) if lines else ""
    tail = tail.replace("\\", "/")
    return tail[:limit]


_STRUCTURED_FAIL_CLOSED_CODES = frozenset(
    {
        "GAP_UNSUPPORTED_SUBMODE",
        "OCCT_FILLET_TOPOLOGY_ERROR",
        "REGION_ANCHOR_NOT_FOUND",
        "ASSEMBLY_COMPONENT_FAILED",
        "CROSSCAD_GAP_REJECTED",
        "EXPORT_UNDECLARED_VENDOR_FIELD",
        "EXPORT_SILENT_INTENT_LOSS",
        "UNDECLARED_VENDOR_FIELD",
        "SKETCH_INTENT_UNEXPORTED",
    }
)


def _classify_l3_error(compiled: dict[str, Any]) -> tuple[str, str]:
    """Classify FreeCADCmd L3 build failures into deterministic sub-reason codes."""
    if compiled.get("timed_out"):
        return "TIMEOUT", _sanitize_detail(str(compiled.get("error") or "timed out"))
    if compiled.get("crashed") or (
        isinstance(compiled.get("returncode"), int)
        and (compiled["returncode"] < 0 or compiled["returncode"] == 139)
    ):
        return "KERNEL_CRASH", _sanitize_detail(str(compiled.get("error") or "SIGSEGV"))

    combined = f"{compiled.get('output') or ''}\n{compiled.get('error') or ''}"
    low = combined.lower()
    detail = _sanitize_detail(combined)

    upstream_code = str(compiled.get("error_code") or "").strip()
    if upstream_code in _STRUCTURED_FAIL_CLOSED_CODES:
        return upstream_code, detail or upstream_code
    if compiled.get("degraded"):
        return upstream_code or "DEGRADED_REBUILD", detail or "degraded rebuild"

    if "compound' object has no attribute 'centerofmass" in low or "centerofmass" in low and "compound" in low:
        return "OCCT_COMPOUND_CENTER_OF_MASS_BUG", detail
    if "wire is not closed" in low or "makeface" in low or "failed to create face" in low or "brepbuilderapi_makeface" in low or "wire(" in low:
        return "OCCT_WIRE_OR_FACE_FAILED", detail
    if "brep_api: command not done" in low or "null shape" in low or "boolean" in low or "fuse" in low or ".cut(" in low or ".common(" in low or "no solid geometry" in low:
        return "OCCT_BOOLEAN_OR_SOLID_FAILED", detail
    if "degenerate" in low or "zero length" in low or "collinear" in low or "radius" in low or "curve" in low or "arc(" in low:
        return "OCCT_DEGENERATE_CURVE", detail
    if "unsupported node type" in low or "not implemented" in low:
        return "L3_UNSUPPORTED_NODE", detail
    if "fillet" in low or "chamfer" in low or "shell" in low or "thickness" in low or "draft" in low or "revolve" in low or "sweep" in low or "loft" in low:
        return "OCCT_FEATURE_OP_FAILED", detail
    return "OCCT_OTHER_BUILD_ERROR", detail


def _validate_baseline_sanity(baseline: dict[str, Any], output_kind: str) -> tuple[bool, str | None, str | None]:
    area = float(baseline.get("surface_area_m2") or 0.0)
    vol = float(baseline.get("volume_m3") or 0.0)
    if output_kind == "open_sheet":
        if area <= 0.0:
            return False, "BASELINE_ZERO_AREA", f"open_sheet surface_area_m2={area} <= 0"
        if baseline.get("solid_count", 0) not in (0, None):
            return False, "BASELINE_OPEN_SHEET_FAKE_SOLID", f"open_sheet reported fake solid_count={baseline.get('solid_count')}"
        return True, None, None
    if vol < 0.0:
        return False, "BASELINE_NEGATIVE_VOLUME", f"solid volume_m3={vol} < 0"
    if vol == 0.0:
        return False, "BASELINE_ZERO_VOLUME", "solid volume_m3=0"
    if area <= 0.0:
        return False, "BASELINE_ZERO_AREA", f"solid surface_area_m2={area} <= 0"
    return True, None, None


def run_isolated_l3(
    graph: dict[str, Any],
    *,
    item_id: str,
    dataset: str = "synthetic_mit",
    freecadcmd: list[str] | None = None,
    timeout: float = 45.0,
    with_referee: bool = False,
    expected_baseline: dict[str, Any] | None = None,
    referee_samples: int = 256,
) -> dict[str, Any]:
    """Run S2 (L0) -> S3 (L2) -> S4 (isolated headless FreeCAD L3 + optional OCCT referee)."""
    record: dict[str, Any] = {
        "item_id": item_id,
        "dataset": dataset,
        "s1_transpiled": True,
        "s2_l0_valid": False,
        "s3_l2_compiled": False,
        "s4_l3_reloaded_match": False,
        "output_kind": None,
        "node_types": {},
        "self_heal_warnings": [],
        "error_stage": None,
        "error_code": None,
        "error_detail": None,
        "l3_verdict": None,
        "referee_max_mm": None,
        "referee_p95_mm": None,
    }

    # S2: L0 offline validation + strict verify_export
    l0 = run_l0_gate(graph, strict_intent=True, strict_fields=True)
    record["output_kind"] = l0["output_kind"]
    record["node_types"] = l0["node_types"]
    record["self_heal_warnings"] = l0["self_heal_warnings"]
    record["profile15_features"] = extract_profile15_metrics(graph)
    record["sketch_intent"] = extract_sketch_intent_metrics(
        graph,
        dataset=dataset,
        validation_warnings=l0.get("warnings"),
        validation_errors=l0.get("errors"),
        design_intent_metrics=None,
    )
    if not l0["ok"]:
        first_err = l0["errors"][0] if l0["errors"] else {"code": "L0_INVALID", "message": "L0 validation failed"}
        record["error_stage"] = "S2_l0"
        record["error_code"] = first_err.get("code", "L0_INVALID")
        record["error_detail"] = first_err.get("message", "")
        return record
    record["s2_l0_valid"] = True

    # S3: L2 offline FreeCAD adapter check
    l2 = run_l2_gate(graph)
    if not l2["ok"]:
        record["error_stage"] = "S3_l2"
        if l2.get("gaps"):
            first_gap = l2["gaps"][0]
            record["error_code"] = str(first_gap.get("code", "L2_GAP")) if isinstance(first_gap, dict) else str(first_gap)
            record["error_detail"] = str(first_gap.get("message", "")) if isinstance(first_gap, dict) else ""
        else:
            record["error_code"] = (l2.get("codes") or ["L2_REJECTED"])[0]
            record["error_detail"] = str(l2.get("error") or "Adapter rejected IR at L2")
        return record
    record["s3_l2_compiled"] = True

    # S4: Isolated headless FreeCAD subprocess
    try:
        cmd = resolve_freecadcmd(freecadcmd)
    except RuntimeError as exc:
        record["error_stage"] = "S4_l3"
        record["error_code"] = "FREECAD_NOT_FOUND"
        record["error_detail"] = str(exc)
        return record

    try:
        from freecad_mcp.crosscad.compiler import compile_ir_graph
    except ImportError as exc:
        record["error_stage"] = "S4_l3"
        record["error_code"] = "FREECAD_MCP_MISSING"
        record["error_detail"] = str(exc)
        return record

    output_kind = l0["output_kind"]
    with tempfile.TemporaryDirectory(prefix="cc_bench_l3_") as td:
        out_fcstd = Path(td) / f"{item_id}.FCStd"
        try:
            compiled = compile_ir_graph(graph, out_fcstd, freecadcmd=cmd, timeout=timeout)
        except subprocess.TimeoutExpired:
            record["error_stage"] = "S4_l3"
            record["error_code"] = "TIMEOUT"
            record["error_detail"] = f"FreeCADCmd timed out after {timeout:g}s"
            return record
        except Exception as exc:  # noqa: BLE001
            record["error_stage"] = "S4_l3"
            record["error_code"] = "SUBPROCESS_EXCEPTION"
            record["error_detail"] = str(exc)[:500]
            return record

        if isinstance(compiled.get("design_intent_metrics"), dict):
            record["sketch_intent"] = extract_sketch_intent_metrics(
                graph,
                dataset=dataset,
                validation_warnings=l0.get("warnings"),
                validation_errors=l0.get("errors"),
                design_intent_metrics=compiled.get("design_intent_metrics"),
            )

        if not compiled.get("ok"):
            err_code, err_detail = _classify_l3_error(compiled)
            record["error_stage"] = "S4_l3"
            record["error_code"] = err_code
            record["error_detail"] = err_detail
            return record

        actual_bl = compiled.get("baseline")
        verify_mode = compiled.get("verify_mode")
        if verify_mode != "final_reload" or not isinstance(actual_bl, dict):
            record["error_stage"] = "S4_l3"
            record["error_code"] = "MISSING_FINAL_RELOAD_BASELINE"
            record["error_detail"] = f"verify_mode={verify_mode!r}, baseline present={isinstance(actual_bl, dict)}"
            return record

        sane_ok, sane_code, sane_err = _validate_baseline_sanity(actual_bl, output_kind)
        if not sane_ok:
            record["error_stage"] = "S4_l3"
            record["error_code"] = sane_code or "BASELINE_SANITY_FAILED"
            record["error_detail"] = sane_err
            return record

        actual_bl = dict(actual_bl)
        if (
            output_kind == "open_sheet"
            and actual_bl.get("area_centroid_m") is None
            and actual_bl.get("center_of_mass_m") is None
        ):
            centroid_m = _measure_open_sheet_centroid_m(out_fcstd, cmd, timeout)
            if centroid_m is not None:
                actual_bl["area_centroid_m"] = centroid_m

        # Compare against external expected baseline if provided; otherwise verify comparator self-consistency.
        ref_bl = expected_baseline if expected_baseline is not None else actual_bl
        cmp_res = cx_baseline.compare(ref_bl, actual_bl, output_kind=output_kind)
        verdict = str(cmp_res.get("verdict", "UNKNOWN"))
        record["l3_verdict"] = verdict
        if not verdict.startswith("PASS"):
            record["error_stage"] = "S4_l3"
            record["error_code"] = f"BASELINE_{verdict}"
            record["error_detail"] = "; ".join(cmp_res.get("failures") or [])[:500]
            return record

        if with_referee:
            step_path = Path(td) / f"{item_id}.step"
            try:
                exported_ok = _export_fcstd_to_step(out_fcstd, step_path, cmd, timeout)
            except subprocess.TimeoutExpired:
                record["error_stage"] = "S4_referee"
                record["error_code"] = "REFEREE_STEP_EXPORT_TIMEOUT"
                return record
            if not exported_ok:
                record["error_stage"] = "S4_referee"
                record["error_code"] = "REFEREE_STEP_EXPORT_FAILED"
                record["error_detail"] = "Failed to export temporary STEP for OCCT referee cross-check"
                return record
            ref_res = run_occt_referee(
                out_fcstd,
                step_path,
                samples=referee_samples,
                timeout=timeout,
                freecadcmd=cmd,
            )
            if not ref_res.get("ok"):
                record["error_stage"] = "S4_referee"
                record["error_code"] = "REFEREE_FAILED"
                record["error_detail"] = str(ref_res.get("error", ""))[:500]
                return record
            sym_max = ref_res["distance"]["symmetric_max_mm"]
            sym_p95 = ref_res["distance"]["symmetric_p95_mm"]
            record["referee_max_mm"] = sym_max
            record["referee_p95_mm"] = sym_p95
            if sym_max is None or sym_max > 1e-2:
                record["error_stage"] = "S4_referee"
                record["error_code"] = "REFEREE_DISTANCE_EXCEEDED"
                record["error_detail"] = f"symmetric_max_mm={sym_max} > 0.01"
                return record

        record["s4_l3_reloaded_match"] = True
        return record
