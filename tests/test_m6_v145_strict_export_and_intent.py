"""Regression tests for BENCH-M6 (v1.4.5 strict verify_export & 2.0 sketch intent coverage)."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import crosscad_ir as cx
import pytest

from crosscad_bench.referee import resolve_freecadcmd
from crosscad_bench.runners.l0_l2_gate import extract_sketch_intent_metrics, run_l0_gate
from crosscad_bench.transpilers import (
    run_fcstd_roundtrip,
    transpile_deepcad,
    transpile_fusion360,
)
from crosscad_bench.triage import build_summary, render_summary_markdown


def _minimal_ir_with_sketch() -> dict:
    return {
        "schema_version": "crosscad-ir/1.4",
        "units": "meters",
        "extrude_direction_basis": "sketch_frame",
        "nodes": [
            {
                "id": "sk_1",
                "type": "sketch",
                "ref": {"plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]}},
                "frame": {"origin": [0.0, 0.0, 0.0], "xdir": [1.0, 0.0, 0.0], "ydir": [0.0, 1.0, 0.0]},
                "profile": [
                    {"kind": "rectangle", "cx": 0.02, "cy": 0.015, "width": 0.04, "height": 0.03},
                ],
            },
            {
                "id": "ex_1",
                "type": "extrude",
                "sketch": "sk_1",
                "operation": "boss",
                "end": "blind",
                "depth": 0.01,
            },
        ],
    }


def _has_freecad() -> bool:
    try:
        resolve_freecadcmd()
        return True
    except RuntimeError:
        return False


def test_run_l0_gate_blocks_undeclared_vendor_field() -> None:
    graph = _minimal_ir_with_sketch()
    graph["x_undeclared_vendor_foo"] = 123
    res = run_l0_gate(graph, profile="1.4", strict_intent=True, strict_fields=True)
    assert res["ok"] is False
    assert res["verify_code"] in ("EXPORT_UNDECLARED_VENDOR_FIELD", "L0_EXPORT_INVALID:UNDECLARED_VENDOR_FIELD")
    assert any(e.get("code") == "UNDECLARED_VENDOR_FIELD" for e in res["errors"])

    si = extract_sketch_intent_metrics(
        graph,
        dataset="deepcad",
        validation_warnings=res["warnings"],
        validation_errors=res["errors"],
    )
    assert si["undeclared_vendor_field_count"] >= 1


def test_run_l0_gate_blocks_silent_unexported_sketch_intent() -> None:
    graph = _minimal_ir_with_sketch()
    graph["nodes"][0]["intent_summary"] = {
        "source_constraint_count": 3,
        "source_dimension_count": 1,
        "dropped_external_relations": 0,
    }
    res = run_l0_gate(graph, profile="1.4", strict_intent=True, strict_fields=True)
    assert res["ok"] is False
    assert res["verify_code"] == "EXPORT_SILENT_INTENT_LOSS"
    assert any(e.get("code") == "SKETCH_INTENT_UNEXPORTED" for e in res["errors"])

    si = extract_sketch_intent_metrics(
        graph,
        dataset="freecad_library",
        validation_warnings=res["warnings"],
    )
    assert si["silent_unexported_count"] == 1
    assert si["constraints_source"] == 3
    assert si["dimensions_source"] == 1


def test_transpilers_pass_strict_verify_export_and_mark_no_source_intent() -> None:
    deepcad_sample = {
        "entities": {
            "sk1": {
                "type": "Sketch",
                "transform": {"origin": {"x": 0, "y": 0, "z": 0}},
                "curves": [
                    {"type": "Circle3D", "center_point": {"x": 0, "y": 0}, "radius": 0.2},
                ],
            },
            "ex1": {
                "type": "ExtrudeFeature",
                "profiles": [{"sketch": "sk1"}],
                "operation": "NewBodyFeatureOperation",
                "extent_type": "OneSideFeatureExtentType",
                "extent_one": {"distance": {"value": 0.3}},
            },
        },
        "sequence": [{"entity": "sk1", "type": "Sketch"}, {"entity": "ex1", "type": "ExtrudeFeature"}],
    }
    g_dc, meta_dc = transpile_deepcad(deepcad_sample)
    assert meta_dc["source_intent_available"] is False
    ve_dc = cx.verify_export(g_dc, profile="1.4", strict_intent=True, strict_fields=True)
    assert ve_dc["ok"] is True, ve_dc

    fusion_sample = {
        "entities": {
            "sk1": {
                "type": "Sketch",
                "transform": {"origin": {"x": 0, "y": 0, "z": 0}},
                "curves": {
                    "c1": {"type": "SketchCircle", "center_point": {"x": 0, "y": 0}, "radius": 2.0},
                },
            },
            "ex1": {
                "type": "ExtrudeFeature",
                "profiles": [{"sketch": "sk1"}],
                "operation": "NewBodyFeatureOperation",
                "extent_type": "OneSideFeatureExtentType",
                "extent_one": {"distance": {"value": 3.0}},
            },
        },
        "timeline": [{"entity": "sk1"}, {"entity": "ex1"}],
    }
    g_f360, meta_f360 = transpile_fusion360(fusion_sample)
    assert meta_f360["source_intent_available"] is False
    ve_f360 = cx.verify_export(g_f360, profile="1.4", strict_intent=True, strict_fields=True)
    assert ve_f360["ok"] is True, ve_f360

    parts_sample = {
        "parts": {
            "part_1": {
                "coordinate_system": {"Euler Angles": [0.0, 0.0, 0.0], "Translation Vector": [0.0, 0.0, 0.0]},
                "sketch": {
                    "face_1": {
                        "loop_1": {
                            "circle_1": {"Center": [0.0, 0.0], "Radius": 0.25},
                        }
                    }
                },
                "extrusion": {
                    "extrude_depth_towards_normal": 0.2,
                    "extrude_depth_opposite_normal": 0.0,
                    "operation": "NewBodyFeatureOperation",
                },
            }
        }
    }
    g_parts, meta_parts = transpile_deepcad(parts_sample)
    assert meta_parts["source_intent_available"] is False
    ve_parts = cx.verify_export(g_parts, profile="1.4", strict_intent=True, strict_fields=True)
    assert ve_parts["ok"] is True, ve_parts


def test_sketch_intent_coverage_aggregation_is_deterministic() -> None:
    recs = [
        {
            "item_id": "dc_1",
            "dataset": "deepcad",
            "s1_transpiled": True,
            "s2_l0_valid": True,
            "s3_l2_compiled": True,
            "s4_l3_reloaded_match": True,
            "sketch_intent": {
                "source_intent_available": False,
                "has_sketch_intent": False,
                "sketches_total": 2,
                "fully_defined_sketches": 0,
                "constraints_source": 0,
                "constraints_exported": 0,
                "constraints_retained": 0,
                "constraints_rolled_back": 0,
                "dimensions_source": 0,
                "dimensions_exported": 0,
                "dimensions_retained": 0,
                "dimensions_rolled_back": 0,
                "dropped_external_relations": 0,
                "dropped_unsupported_anchors": 0,
                "auxiliary_added": 0,
                "silent_unexported_count": 0,
                "undeclared_vendor_field_count": 0,
            },
        },
        {
            "item_id": "fc_1",
            "dataset": "freecad_library",
            "s1_transpiled": True,
            "s2_l0_valid": True,
            "s3_l2_compiled": True,
            "s4_l3_reloaded_match": True,
            "sketch_intent": {
                "source_intent_available": True,
                "has_sketch_intent": True,
                "sketches_total": 1,
                "fully_defined_sketches": 1,
                "constraints_source": 6,
                "constraints_exported": 6,
                "constraints_retained": 5,
                "constraints_rolled_back": 1,
                "dimensions_source": 2,
                "dimensions_exported": 2,
                "dimensions_retained": 2,
                "dimensions_rolled_back": 0,
                "dropped_external_relations": 1,
                "dropped_unsupported_anchors": 0,
                "auxiliary_added": 0,
                "silent_unexported_count": 0,
                "undeclared_vendor_field_count": 0,
            },
        },
    ]
    s1 = build_summary(recs)
    s2 = build_summary(list(reversed(recs)))
    assert s1 == s2
    sic = s1["sketch_intent_coverage"]
    assert sic["models_with_sketch_intent"] == 1
    assert sic["sketches_total"] == 3
    assert sic["fully_defined_sketches"] == 1
    assert sic["constraints_exported"] == 6
    assert sic["constraints_retained"] == 5
    assert sic["dimensions_retained"] == 2
    assert sic["dropped_external_relations"] == 1
    assert sic["silent_unexported_count"] == 0
    assert sic["undeclared_vendor_field_count"] == 0
    assert sic["by_dataset"]["deepcad"]["source_intent_available"] is False
    assert sic["by_dataset"]["freecad_library"]["source_intent_available"] is True

    md = render_summary_markdown(s1)
    assert "## Sketch Design Intent Coverage (2.0)" in md
    assert "| `deepcad` | `false` |" in md
    assert "| `freecad_library` | `true` |" in md


@pytest.mark.skipif(not _has_freecad(), reason="FreeCADCmd not installed")
def test_fcstd_constrained_sketch_roundtrip_reports_intent_metrics() -> None:
    gen_script = r"""
import sys, FreeCAD, Part, Sketcher
out_path = sys.argv[-1]
doc = FreeCAD.newDocument("IntentTest")
body = doc.addObject("PartDesign::Body", "Body")
sk = body.newObject("Sketcher::SketchObject", "Sketch")
sk.addGeometry(Part.LineSegment(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(40, 0, 0)), False)
sk.addGeometry(Part.LineSegment(FreeCAD.Vector(40, 0, 0), FreeCAD.Vector(40, 30, 0)), False)
sk.addGeometry(Part.LineSegment(FreeCAD.Vector(40, 30, 0), FreeCAD.Vector(0, 30, 0)), False)
sk.addGeometry(Part.LineSegment(FreeCAD.Vector(0, 30, 0), FreeCAD.Vector(0, 0, 0)), False)
sk.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
sk.addConstraint(Sketcher.Constraint("Coincident", 1, 2, 2, 1))
sk.addConstraint(Sketcher.Constraint("Coincident", 2, 2, 3, 1))
sk.addConstraint(Sketcher.Constraint("Coincident", 3, 2, 0, 1))
sk.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
sk.addConstraint(Sketcher.Constraint("Horizontal", 0))
sk.addConstraint(Sketcher.Constraint("Horizontal", 2))
sk.addConstraint(Sketcher.Constraint("Vertical", 1))
sk.addConstraint(Sketcher.Constraint("Vertical", 3))
sk.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, 40.0))
sk.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, 30.0))
pad = body.newObject("PartDesign::Pad", "Pad")
pad.Profile = sk
pad.Length = 10.0
doc.recompute()
doc.saveAs(out_path)
FreeCAD.closeDocument(doc.Name)
"""
    cmd = resolve_freecadcmd()
    with tempfile.TemporaryDirectory(prefix="fc_intent_") as td:
        script_p = Path(td) / "gen.py"
        fc_p = Path(td) / "rect_intent.FCStd"
        script_p.write_text(gen_script, encoding="utf-8")
        proc = subprocess.run([*cmd, str(script_p), str(fc_p)], capture_output=True, text=True, check=True)
        assert proc.returncode == 0
        rt = run_fcstd_roundtrip(fc_p, freecadcmd=cmd, timeout=60.0)
        assert rt["error_code"] is None, rt
        assert rt["compare"]["verdict"].startswith("PASS"), rt["compare"]
        si = rt["sketch_intent"]
        assert si["source_intent_available"] is True
        assert si["has_sketch_intent"] is True
        assert si["constraints_exported"] > 0
        assert si["dimensions_exported"] == 2
        assert si["constraints_retained"] > 0
        assert si["dimensions_retained"] == 2
        assert si["silent_unexported_count"] == 0
        assert si["undeclared_vendor_field_count"] == 0
