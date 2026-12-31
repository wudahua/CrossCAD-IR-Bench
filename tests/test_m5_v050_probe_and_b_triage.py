"""M5 regression tests: Bug 4 _PROBE_SCRIPT single-tip volume & Bug 5 b_transpiler_subreasons."""

from __future__ import annotations

import math
import subprocess
import tempfile
from pathlib import Path

import pytest

from crosscad_bench.referee import resolve_freecadcmd
from crosscad_bench.transpilers import probe_fcstd_source
from crosscad_bench.triage import (
    CAT_B,
    build_summary,
    classify_record,
    cluster_b_subreasons,
    render_summary_markdown,
)


def _has_freecad() -> bool:
    try:
        resolve_freecadcmd()
        return True
    except RuntimeError:
        return False


def test_b_transpiler_subreasons_and_l0_export_invalid_routing() -> None:
    recs = [
        {
            "item_id": "fc_b1",
            "dataset": "freecad_library",
            "s1_transpiled": False,
            "s2_l0_valid": False,
            "s3_l2_compiled": False,
            "s4_l3_reloaded_match": False,
            "error_stage": "S1_transpile",
            "error_code": "L0_EXPORT_INVALID:SKETCH_NOT_PRECEDING",
        },
        {
            "item_id": "fc_b2",
            "dataset": "freecad_library",
            "s1_transpiled": False,
            "s2_l0_valid": False,
            "s3_l2_compiled": False,
            "s4_l3_reloaded_match": False,
            "error_stage": "S1_transpile",
            "error_code": "L0_EXPORT_INVALID:FAKE_ZERO_ANCHOR",
        },
    ]
    for r in recs:
        assert classify_record(r) == CAT_B
    subs = cluster_b_subreasons(recs)
    assert len(subs) == 2
    assert {s["error_code"] for s in subs} == {
        "L0_EXPORT_INVALID:SKETCH_NOT_PRECEDING",
        "L0_EXPORT_INVALID:FAKE_ZERO_ANCHOR",
    }
    md = render_summary_markdown(build_summary(recs))
    assert "## `B_transpiler_or_exporter` Failure Sub-Reason Breakdown" in md
    assert "L0_EXPORT_INVALID:SKETCH_NOT_PRECEDING" in md


@pytest.mark.skipif(not _has_freecad(), reason="FreeCADCmd not installed")
def test_probe_fcstd_no_double_counting_body_and_boolean_cut() -> None:
    cmd = resolve_freecadcmd()
    gen_script = r"""
import sys, FreeCAD, Part, Sketcher

out_body, out_cut, out_legacy = sys.argv[-3], sys.argv[-2], sys.argv[-1]

# 1. PartDesign::Body with Pad (40x30x20 = 24000 mm^3) - Pocket (10x10x20 = 2000 mm^3) => 22000 mm^3
doc = FreeCAD.newDocument("body_doc")
body = doc.addObject("PartDesign::Body", "Body")
sk1 = doc.addObject("Sketcher::SketchObject", "Sketch1")
body.addObject(sk1)
sk1.addGeometry([
    Part.LineSegment(FreeCAD.Vector(-20, -15, 0), FreeCAD.Vector(20, -15, 0)),
    Part.LineSegment(FreeCAD.Vector(20, -15, 0), FreeCAD.Vector(20, 15, 0)),
    Part.LineSegment(FreeCAD.Vector(20, 15, 0), FreeCAD.Vector(-20, 15, 0)),
    Part.LineSegment(FreeCAD.Vector(-20, 15, 0), FreeCAD.Vector(-20, -15, 0)),
], False)
for i in range(4):
    sk1.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
pad = doc.addObject("PartDesign::Pad", "Pad")
body.addObject(pad)
pad.Profile = sk1
pad.Length = 20.0
sk2 = doc.addObject("Sketcher::SketchObject", "Sketch2")
body.addObject(sk2)
sk2.Placement = FreeCAD.Placement(FreeCAD.Vector(0, 0, 20), FreeCAD.Rotation())
sk2.addGeometry([
    Part.LineSegment(FreeCAD.Vector(-5, -5, 0), FreeCAD.Vector(5, -5, 0)),
    Part.LineSegment(FreeCAD.Vector(5, -5, 0), FreeCAD.Vector(5, 5, 0)),
    Part.LineSegment(FreeCAD.Vector(5, 5, 0), FreeCAD.Vector(-5, 5, 0)),
    Part.LineSegment(FreeCAD.Vector(-5, 5, 0), FreeCAD.Vector(-5, -5, 0)),
], False)
for i in range(4):
    sk2.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
pkt = doc.addObject("PartDesign::Pocket", "Pocket")
body.addObject(pkt)
pkt.Profile = sk2
pkt.Length = 20.0
doc.recompute()
doc.saveAs(out_body)
FreeCAD.closeDocument(doc.Name)

# 2. Part::Cut (Box 40x30x20 - Cylinder r=5 h=20)
doc2 = FreeCAD.newDocument("cut_doc")
box = doc2.addObject("Part::Box", "Box")
box.Length, box.Width, box.Height = 40.0, 30.0, 20.0
cyl = doc2.addObject("Part::Cylinder", "Cyl")
cyl.Radius, cyl.Height = 5.0, 20.0
cyl.Placement = FreeCAD.Placement(FreeCAD.Vector(20, 15, 0), FreeCAD.Rotation())
cut = doc2.addObject("Part::Cut", "Cut")
cut.Base = box
cut.Tool = cyl
doc2.recompute()
doc2.saveAs(out_cut)
FreeCAD.closeDocument(doc2.Name)

# 3. Legacy Body-less Pad -> Sketch -> Pocket chain
doc3 = FreeCAD.newDocument("legacy_doc")
lsk1 = doc3.addObject("Sketcher::SketchObject", "LSk1")
lsk1.addGeometry([
    Part.LineSegment(FreeCAD.Vector(-20, -15, 0), FreeCAD.Vector(20, -15, 0)),
    Part.LineSegment(FreeCAD.Vector(20, -15, 0), FreeCAD.Vector(20, 15, 0)),
    Part.LineSegment(FreeCAD.Vector(20, 15, 0), FreeCAD.Vector(-20, 15, 0)),
    Part.LineSegment(FreeCAD.Vector(-20, 15, 0), FreeCAD.Vector(-20, -15, 0)),
], False)
for i in range(4):
    lsk1.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
lpad = doc3.addObject("PartDesign::Pad", "LPad")
lpad.Profile = lsk1
lpad.Length = 20.0
doc3.recompute()
lsk2 = doc3.addObject("Sketcher::SketchObject", "LSk2")
lsk2.AttachmentSupport = [(lpad, "Face6")]
lsk2.MapMode = "FlatFace"
lsk2.addGeometry([
    Part.LineSegment(FreeCAD.Vector(-5, -5, 0), FreeCAD.Vector(5, -5, 0)),
    Part.LineSegment(FreeCAD.Vector(5, -5, 0), FreeCAD.Vector(5, 5, 0)),
    Part.LineSegment(FreeCAD.Vector(5, 5, 0), FreeCAD.Vector(-5, 5, 0)),
    Part.LineSegment(FreeCAD.Vector(-5, 5, 0), FreeCAD.Vector(-5, -5, 0)),
], False)
for i in range(4):
    lsk2.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
lpkt = doc3.addObject("PartDesign::Pocket", "LPocket")
lpkt.BaseFeature = lpad
lpkt.Profile = lsk2
lpkt.Length = 20.0
doc3.recompute()
doc3.saveAs(out_legacy)
FreeCAD.closeDocument(doc3.Name)
"""
    with tempfile.TemporaryDirectory(prefix="m5_probe_") as td:
        tp = Path(td)
        sp = tp / "gen.py"
        sp.write_text(gen_script, encoding="utf-8")
        p_body = tp / "body.FCStd"
        p_cut = tp / "cut.FCStd"
        p_leg = tp / "legacy.FCStd"
        proc = subprocess.run(
            [*cmd, str(sp), str(p_body), str(p_cut), str(p_leg)],
            capture_output=True,
            text=True,
            check=True,
        )
        assert proc.returncode == 0

        res_body = probe_fcstd_source(p_body, freecadcmd=cmd)
        assert res_body["object_count"] == 1
        assert abs(res_body["baseline"]["volume_m3"] - 22_000.0e-9) < 1e-8

        expected_cut_m3 = (24_000.0 - math.pi * 25.0 * 20.0) * 1e-9
        res_cut = probe_fcstd_source(p_cut, freecadcmd=cmd)
        assert res_cut["object_count"] == 1
        assert abs(res_cut["baseline"]["volume_m3"] - expected_cut_m3) < 1e-8

        res_leg = probe_fcstd_source(p_leg, freecadcmd=cmd)
        assert res_leg["object_count"] == 1
        assert abs(res_leg["baseline"]["volume_m3"] - 22_000.0e-9) < 1e-8
