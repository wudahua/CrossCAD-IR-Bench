"""`.FCStd` roundtrip wrapper: dead B-Rep probe -> baseline -> exporter.py -> IR 1.4 -> compiler.py."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import crosscad_ir as cx
import crosscad_ir.baseline as cx_baseline

from ..runners.headless_freecad_l3 import _classify_l3_error, resolve_freecadcmd
from ..runners.l0_l2_gate import extract_profile15_metrics, extract_sketch_intent_metrics, run_l0_gate
from .errors import DirtySourceDataError, ProtocolSemanticGapError, TranspilerGapError

PROTOCOL_GAP_FC_TYPES = frozenset(
    {
        "Part::Ellipsoid",
        "PartDesign::AdditiveEllipsoid",
        "PartDesign::SubtractiveEllipsoid",
        "PartDesign::Scaled",
        "Part::Spiral",
        "PartDesign::SubShapeBinder",
        "PartDesign::ShapeBinder",
    }
)

_PROBE_SCRIPT = r"""
import json, sys
import FreeCAD, Part

for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(line_buffering=True)
    except Exception:
        pass

src = sys.argv[-2]
out_path = sys.argv[-1]
doc = FreeCAD.openDocument(src)
try:
    _SKIP_PREFIXES = (
        "Sketcher::",
        "PartDesign::Plane",
        "PartDesign::Line",
        "PartDesign::Point",
        "PartDesign::CoordinateSystem",
        "PartDesign::ShapeBinder",
        "PartDesign::SubShapeBinder",
        "App::Origin",
        "App::Line",
        "App::Plane",
        "App::Point",
        "App::DocumentObjectGroup",
        "Spreadsheet::",
        "TechDraw::",
        "Drawing::",
        "Mesh::",
    )

    def _is_geom(o):
        return (
            o is not None
            and hasattr(o, "Shape")
            and not o.Shape.isNull()
            and not o.TypeId.startswith(_SKIP_PREFIXES)
            and o.TypeId != "App::Part"
        )

    def _is_2d_only(o):
        sh = o.Shape
        return len(sh.Solids) == 0 and len(sh.Faces) == 0

    def _collect_consumed_refs(root):
        # Transitively collect geometry objects referenced via OutList / Support / AttachmentSupport.
        consumed = set()
        stack = []
        def _push_deps(obj):
            for dep in getattr(obj, "OutList", None) or []:
                stack.append(dep)
            for attr in ("Support", "AttachmentSupport"):
                sup = getattr(obj, attr, None)
                if not sup:
                    continue
                if isinstance(sup, (list, tuple)):
                    for item in sup:
                        if isinstance(item, (list, tuple)) and item:
                            stack.append(item[0])
                        else:
                            stack.append(item)
                else:
                    stack.append(sup)
        _push_deps(root)
        visited = set()
        while stack:
            cur = stack.pop()
            if cur is None or not hasattr(cur, "Name") or cur.Name in visited:
                continue
            visited.add(cur.Name)
            if cur.Name != root.Name and hasattr(cur, "Shape") and not cur.Shape.isNull():
                if not cur.TypeId.startswith(_SKIP_PREFIXES) and cur.TypeId != "App::Part":
                    consumed.add(cur.Name)
            _push_deps(cur)
        return consumed

    def _global_placement(obj, parent_map):
        pl = obj.Placement.copy() if hasattr(obj, "Placement") else FreeCAD.Placement()
        cur = obj.Name
        seen = {cur}
        while cur in parent_map:
            par = parent_map[cur]
            if par.Name in seen:
                break
            seen.add(par.Name)
            if hasattr(par, "Placement"):
                pl = par.Placement.multiply(pl)
            cur = par.Name
        return pl

    all_objs = [o for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull()]
    parametric_types = {"PartDesign::Pad", "PartDesign::Pocket", "PartDesign::Revolution",
                        "PartDesign::Groove", "PartDesign::Fillet", "PartDesign::Chamfer",
                        "PartDesign::Hole", "Part::Box", "Part::Cylinder", "Part::Extrusion",
                        "Part::Fuse", "Part::Cut", "Part::Common", "Sketcher::SketchObject"}
    has_parametric = any(o.TypeId in parametric_types for o in all_objs)
    dead_brep_only = bool(all_objs) and all(o.TypeId == "Part::Feature" for o in all_objs) and not has_parametric

    inside_body = set()
    parent_map = {}
    for o in doc.Objects:
        if o.TypeId == "PartDesign::Body":
            for child in getattr(o, "Group", None) or []:
                inside_body.add(child.Name)
                parent_map[child.Name] = o
        elif o.TypeId == "App::Part":
            for child in getattr(o, "Group", None) or []:
                parent_map[child.Name] = o

    # Prefer explicit crosscad_result_object when present.
    root_objs = []
    meta_name = doc.Meta.get("crosscad_result_object") if hasattr(doc, "Meta") else None
    if meta_name:
        target = doc.getObject(meta_name)
        if target is not None and hasattr(target, "Shape") and not target.Shape.isNull():
            root_objs = [target]

    if not root_objs:
        candidates = [o for o in doc.Objects if _is_geom(o) and o.Name not in inside_body]
        # Filter out pure 2D/wire-only helper objects when solid or face objects exist.
        has_3d_or_face = any(not _is_2d_only(o) for o in candidates)
        if has_3d_or_face:
            candidates = [o for o in candidates if not _is_2d_only(o)]
        consumed = set()
        for o in candidates:
            consumed.update(_collect_consumed_refs(o))
        root_objs = [o for o in candidates if o.Name not in consumed]
        if not root_objs:
            root_objs = candidates

    placed_shapes = []
    for o in root_objs:
        sh = o.Shape.copy()
        if o.Name in parent_map and o.TypeId != "PartDesign::Body":
            anc_pl = _global_placement(parent_map[o.Name], parent_map)
            sh.Placement = anc_pl.multiply(sh.Placement)
        placed_shapes.append(sh)

    solids = []
    shells = []
    for sh in placed_shapes:
        solids.extend(sh.Solids)
        shells.extend(sh.Shells)

    compound = placed_shapes[0] if len(placed_shapes) == 1 else (Part.makeCompound(placed_shapes) if placed_shapes else None)
    baseline = None
    output_kind = "solid"
    if compound is not None and not compound.isNull():
        if solids:
            output_kind = "solid"
            vol_mm3 = float(sum(s.Volume for s in solids))
            area_mm2 = float(sum(s.Area for s in solids))
            if vol_mm3 > 0:
                cx_m = sum(s.CenterOfMass.x * s.Volume for s in solids) / vol_mm3 * 1e-3
                cy_m = sum(s.CenterOfMass.y * s.Volume for s in solids) / vol_mm3 * 1e-3
                cz_m = sum(s.CenterOfMass.z * s.Volume for s in solids) / vol_mm3 * 1e-3
            else:
                cx_m = cy_m = cz_m = 0.0
        else:
            output_kind = "open_sheet"
            vol_mm3 = 0.0
            area_mm2 = float(compound.Area)
            com = compound.CenterOfMass if hasattr(compound, "CenterOfMass") else FreeCAD.Vector(0, 0, 0)
            cx_m, cy_m, cz_m = com.x * 1e-3, com.y * 1e-3, com.z * 1e-3
            total_area = 0.0
            wx = wy = wz = 0.0
            for f in compound.Faces:
                fa = float(f.Area)
                if fa > 1e-12:
                    fc = f.CenterOfMass
                    wx += fc.x * fa
                    wy += fc.y * fa
                    wz += fc.z * fa
                    total_area += fa
            if total_area > 0.0:
                cx_m = wx / total_area * 1e-3
                cy_m = wy / total_area * 1e-3
                cz_m = wz / total_area * 1e-3
        bb = compound.optimalBoundingBox()
        baseline = {
            "units": "meters",
            "density_kg_m3": 1000.0,
            "volume_m3": vol_mm3 * 1e-9,
            "surface_area_m2": area_mm2 * 1e-6,
            "center_of_mass_m": [cx_m, cy_m, cz_m],
            "area_centroid_m": [cx_m, cy_m, cz_m],
            "tight_bbox_m": {
                "min": [bb.XMin * 1e-3, bb.YMin * 1e-3, bb.ZMin * 1e-3],
                "max": [bb.XMax * 1e-3, bb.YMax * 1e-3, bb.ZMax * 1e-3],
            },
            "bbox_is_conservative": False,
        }
    res = {
        "object_count": len(root_objs),
        "root_names": [o.Name for o in root_objs],
        "solid_count": len(solids),
        "shell_count": len(shells),
        "has_parametric": has_parametric,
        "dead_brep_only": dead_brep_only,
        "output_kind": output_kind,
        "baseline": baseline,
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
finally:
    FreeCAD.closeDocument(doc.Name)
"""


def probe_fcstd_source(
    fcstd_path: Path,
    *,
    freecadcmd: list[str] | None = None,
    timeout: float = 45.0,
) -> dict[str, Any]:
    """Inspect a source `.FCStd` file via isolated FreeCADCmd subprocess."""
    cmd = resolve_freecadcmd(freecadcmd)
    src = Path(fcstd_path).resolve()
    if not src.is_file():
        raise DirtySourceDataError("missing_fcstd", f".FCStd file not found: {src}")
    with tempfile.TemporaryDirectory(prefix="fc_probe_") as td:
        script_path = Path(td) / "probe.py"
        out_json = Path(td) / "probe.json"
        script_path.write_text(_PROBE_SCRIPT, encoding="utf-8")
        proc = subprocess.run(
            [*cmd, str(script_path), str(src), str(out_json)],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0 or not out_json.is_file():
            raise DirtySourceDataError(
                "fcstd_open_failed",
                f"Failed to probe {src.name} (rc={proc.returncode}): "
                f"{(proc.stderr or proc.stdout).strip()[:300]}",
            )
        return json.loads(out_json.read_text(encoding="utf-8"))


def run_fcstd_roundtrip(
    fcstd_path: Path,
    *,
    freecadcmd: list[str] | None = None,
    timeout: float = 45.0,
) -> dict[str, Any]:
    """Execute `.FCStd` -> source baseline -> exporter.py -> IR 1.4 -> compiler.py -> compare."""
    cmd = resolve_freecadcmd(freecadcmd)
    try:
        probe = probe_fcstd_source(fcstd_path, freecadcmd=cmd, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise DirtySourceDataError(
            "fcstd_open_failed",
            f"Probe timed out after {timeout:g}s for {Path(fcstd_path).name}",
        ) from exc
    if probe.get("dead_brep_only"):
        raise DirtySourceDataError("dead_brep_only", "Source .FCStd contains only dead imported Part::Feature B-Rep.")
    if not probe.get("object_count"):
        raise DirtySourceDataError("empty_fcstd", "Source .FCStd has no valid B-Rep shapes.")

    from collections import Counter

    from freecad_mcp.crosscad.adapter import evaluate
    from freecad_mcp.crosscad.compiler import compile_ir_graph
    from freecad_mcp.crosscad.exporter import export_fcstd_to_ir

    try:
        exported = export_fcstd_to_ir(Path(fcstd_path), freecadcmd=cmd, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise TranspilerGapError("fcstd_export_timeout", f"exporter.py timed out after {timeout:g}s") from exc
    except Exception as exc:  # noqa: BLE001
        raise TranspilerGapError("fcstd_export_failed", str(exc)[:300]) from exc

    if not exported.get("ok"):
        exp_code = str(exported.get("code") or "fcstd_export_failed")
        exp_msg = str(exported.get("error") or "exporter.py failed to produce valid crosscad-ir/1.4")[:300]
        unsupported = [str(x) for x in (exported.get("unsupported_types") or []) if str(x).strip()]
        if exp_code == "GAP_BREP_ONLY_NO_FEATURE_TREE":
            raise DirtySourceDataError("GAP_BREP_ONLY_NO_FEATURE_TREE", exp_msg)
        if exp_code == "GAP_UNSUPPORTED_FEATURE_TREE":
            proto_hits = sorted(t for t in unsupported if t in PROTOCOL_GAP_FC_TYPES)
            if proto_hits:
                raise ProtocolSemanticGapError(
                    f"fcstd_protocol_gap:{proto_hits[0]}",
                    exp_msg,
                    unsupported_types=unsupported,
                )
            raise TranspilerGapError(
                "GAP_UNSUPPORTED_FEATURE_TREE",
                exp_msg,
                unsupported_types=unsupported,
            )
        raise TranspilerGapError(exp_code, exp_msg, unsupported_types=unsupported)
    graph = exported["ir"]
    l0 = run_l0_gate(graph, strict_intent=True, strict_fields=True)
    nodes = [n for n in (graph.get("nodes") or []) if isinstance(n, dict)]
    node_types = dict(sorted(Counter(str(n.get("type", "unknown")) for n in nodes).items()))
    output_kind = probe.get("output_kind") or cx_baseline.infer_graph_output_kind(graph)
    profile15_features = extract_profile15_metrics(graph)
    sketch_intent = extract_sketch_intent_metrics(
        graph,
        dataset="freecad_library",
        validation_warnings=l0.get("warnings"),
        validation_errors=l0.get("errors"),
        design_intent_metrics=None,
    )

    if not l0.get("ok"):
        first_err = (l0.get("errors") or [{}])[0]
        return {
            "probe": probe,
            "output_kind": output_kind,
            "node_types": node_types,
            "sketch_intent": sketch_intent,
            "profile15_features": profile15_features,
            "ir": graph,
            "l0": l0,
            "l2": {"ok": False},
            "compiled": {"ok": False},
            "compare": None,
            "error_stage": "S2_l0",
            "error_code": str(first_err.get("code") or "L0_INVALID"),
            "error_detail": str(first_err.get("message") or "")[:300],
        }

    l2 = evaluate(graph, level="L2")
    l2_ok = bool(l2.get("accepted") and l2.get("compiled"))
    if not l2_ok:
        gaps = l2.get("gaps") or []
        gcode = (
            str(gaps[0].get("code", "L2_GAP"))
            if gaps and isinstance(gaps[0], dict)
            else str((l2.get("codes") or ["L2_REJECTED"])[0])
        )
        return {
            "probe": probe,
            "output_kind": output_kind,
            "node_types": node_types,
            "sketch_intent": sketch_intent,
            "profile15_features": profile15_features,
            "ir": graph,
            "l0": l0,
            "l2": {"ok": False},
            "compiled": {"ok": False},
            "compare": None,
            "error_stage": "S3_l2",
            "error_code": gcode,
            "error_detail": str(gaps[0].get("message", "") if gaps and isinstance(gaps[0], dict) else "")[:300],
        }

    with tempfile.TemporaryDirectory(prefix="fc_rt_") as td:
        rebuilt_fcstd = Path(td) / "rebuilt.FCStd"
        try:
            compiled = compile_ir_graph(graph, rebuilt_fcstd, freecadcmd=cmd, timeout=timeout)
        except subprocess.TimeoutExpired:
            compiled = {"ok": False, "timed_out": True, "error": f"compile timed out after {timeout:g}s"}
        except Exception as exc:  # noqa: BLE001
            compiled = {"ok": False, "error": str(exc)[:300]}

        if isinstance(compiled.get("design_intent_metrics"), dict):
            sketch_intent = extract_sketch_intent_metrics(
                graph,
                dataset="freecad_library",
                validation_warnings=l0.get("warnings"),
                validation_errors=l0.get("errors"),
                design_intent_metrics=compiled.get("design_intent_metrics"),
            )

        cmp_result = None
        if compiled.get("ok") and probe.get("baseline") and compiled.get("baseline"):
            cmp_result = cx_baseline.compare(
                probe["baseline"],
                compiled["baseline"],
                output_kind=output_kind,
            )

    error_stage = None
    error_code = None
    error_detail = None
    if not compiled.get("ok"):
        error_stage = "S4_l3"
        error_code, error_detail = _classify_l3_error(compiled)
    elif cmp_result and not str(cmp_result.get("verdict", "")).startswith("PASS"):
        error_stage = "S4_l3"
        error_code = f"BASELINE_{cmp_result.get('verdict', 'UNKNOWN')}"
        error_detail = "; ".join(cmp_result.get("failures") or cmp_result.get("unknowns") or [])[:300]

    return {
        "probe": probe,
        "output_kind": output_kind,
        "node_types": node_types,
        "sketch_intent": sketch_intent,
        "profile15_features": profile15_features,
        "ir": graph,
        "l0": l0,
        "l2": {"ok": True},
        "compiled": compiled,
        "compare": cmp_result,
        "error_stage": error_stage,
        "error_code": error_code,
        "error_detail": error_detail,
    }
