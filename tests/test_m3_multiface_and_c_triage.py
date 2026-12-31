"""M3 tests: multi-face lowering, v0.4.0 open_sheet support, C sub-reason clustering, sample_1000."""

from __future__ import annotations

import tempfile
from pathlib import Path

import crosscad_ir as cx
import pytest

from crosscad_bench.manifest import load_manifest
from crosscad_bench.referee import resolve_freecadcmd
from crosscad_bench.runners.headless_freecad_l3 import _classify_l3_error
from crosscad_bench.transpilers import transpile_deepcad
from crosscad_bench.triage import build_summary, cluster_c_subreasons, render_summary_markdown

REPO_ROOT = Path(__file__).resolve().parents[1]


def _has_freecad() -> bool:
    try:
        resolve_freecadcmd()
        return True
    except RuntimeError:
        return False


def test_multi_face_cut_and_intersect_lower_cleanly() -> None:
    doc = {
        "parts": {
            "part_1": {
                "coordinate_system": {"Euler Angles": [0.0, 0.0, 0.0], "Translation Vector": [0.0, 0.0, 0.0]},
                "sketch": {
                    "face_1": {
                        "loop_1": {
                            "line_1": {"Start Point": [0.0, 0.0], "End Point": [1.0, 0.0]},
                            "line_2": {"Start Point": [1.0, 0.0], "End Point": [1.0, 1.0]},
                            "line_3": {"Start Point": [1.0, 1.0], "End Point": [0.0, 1.0]},
                            "line_4": {"Start Point": [0.0, 1.0], "End Point": [0.0, 0.0]},
                        }
                    }
                },
                "extrusion": {"extrude_depth_towards_normal": 0.4, "extrude_depth_opposite_normal": 0.0, "operation": "NewBodyFeatureOperation"},
            },
            "part_2": {
                "coordinate_system": {"Euler Angles": [0.0, 0.0, 0.0], "Translation Vector": [0.0, 0.0, 0.4]},
                "sketch": {
                    "face_1": {"loop_1": {"circle_1": {"Center": [0.25, 0.25], "Radius": 0.1}}},
                    "face_2": {"loop_1": {"circle_1": {"Center": [0.75, 0.75], "Radius": 0.1}}},
                },
                "extrusion": {"extrude_depth_towards_normal": 0.0, "extrude_depth_opposite_normal": 0.4, "operation": "CutFeatureOperation"},
            },
            "part_3": {
                "coordinate_system": {"Euler Angles": [0.0, 0.0, 0.0], "Translation Vector": [0.0, 0.0, 0.0]},
                "sketch": {
                    "face_1": {"loop_1": {"circle_1": {"Center": [0.25, 0.5], "Radius": 0.2}}},
                    "face_2": {"loop_1": {"circle_1": {"Center": [0.75, 0.5], "Radius": 0.2}}},
                },
                "extrusion": {"extrude_depth_towards_normal": 0.4, "extrude_depth_opposite_normal": 0.0, "operation": "IntersectFeatureOperation"},
            },
        }
    }
    graph, meta = transpile_deepcad(doc)
    assert meta["multi_face_expansions"] == 2
    assert cx.validate(graph, profile="1.4").ok
    combines = [n for n in graph["nodes"] if n["type"] == "combine"]
    assert [c["combine_type"] for c in combines] == ["add", "common"]


def test_c_adapter_error_classifier_and_report_section() -> None:
    code1, _ = _classify_l3_error({"output": "Part.OCCError: BRep_API: command not done"})
    assert code1 == "OCCT_BOOLEAN_OR_SOLID_FAILED"
    code2, _ = _classify_l3_error({"output": "ValueError: Wire is not closed"})
    assert code2 == "OCCT_WIRE_OR_FACE_FAILED"
    code3, _ = _classify_l3_error({"timed_out": True, "error": "timeout"})
    assert code3 == "TIMEOUT"

    recs = [
        {
            "item_id": "dc_err_1",
            "dataset": "deepcad",
            "s1_transpiled": True,
            "s2_l0_valid": True,
            "s3_l2_compiled": True,
            "s4_l3_reloaded_match": False,
            "error_stage": "S4_l3",
            "error_code": "OCCT_BOOLEAN_OR_SOLID_FAILED",
        },
        {
            "item_id": "fu_err_1",
            "dataset": "fusion360_gallery",
            "s1_transpiled": True,
            "s2_l0_valid": True,
            "s3_l2_compiled": True,
            "s4_l3_reloaded_match": False,
            "error_stage": "S4_l3",
            "error_code": "BASELINE_NEGATIVE_VOLUME",
        },
    ]
    subs = cluster_c_subreasons(recs)
    assert len(subs) == 2
    summary = build_summary(recs)
    md = render_summary_markdown(summary)
    assert "## `C_adapter_or_kernel` Failure Sub-Reason Breakdown" in md
    assert "OCCT_BOOLEAN_OR_SOLID_FAILED" in md
    assert "BASELINE_NEGATIVE_VOLUME" in md


@pytest.mark.skipif(not _has_freecad(), reason="FreeCADCmd not installed")
def test_v040_standalone_surface_planar_and_native_centroid() -> None:
    from freecad_mcp.crosscad.compiler import compile_ir_graph

    g_planar = {
        "schema_version": "crosscad-ir/1.4",
        "units": "meters",
        "extrude_direction_basis": "sketch_frame",
        "nodes": [
            {
                "id": "sk_1",
                "type": "sketch",
                "ref": {"datum": "front"},
                "frame": {"origin": [0.0, 0.0, 0.0], "xdir": [1.0, 0.0, 0.0], "ydir": [0.0, 1.0, 0.0]},
                "profile": [{"kind": "rectangle", "cx": 0.0, "cy": 0.0, "width": 0.05, "height": 0.04}],
            },
            {"id": "sf_1", "type": "surface_planar", "sketch": "sk_1"},
        ],
    }
    with tempfile.TemporaryDirectory() as td:
        res = compile_ir_graph(g_planar, Path(td) / "planar.FCStd", timeout=30.0)
    assert res["ok"] and res["verify_mode"] == "final_reload"
    bl = res["baseline"]
    assert bl["output_kind"] == "open_sheet"
    assert isinstance(bl.get("area_centroid_m"), list) and len(bl["area_centroid_m"]) == 3


def test_sample_1000_manifest_quotas_and_pinned_commits() -> None:
    mp = REPO_ROOT / "manifests" / "sample_1000_seed20261231.json"
    if not mp.is_file():
        pytest.skip("sample_1000_seed20261231.json not generated yet")
    m = load_manifest(mp)
    assert m["seed"] == 20261231
    assert len(m["items"]) == 1000
    counts: dict[str, int] = {}
    for it in m["items"]:
        counts[it["dataset"]] = counts.get(it["dataset"], 0) + 1
        if it["dataset"] == "freecad_library":
            sha = it.get("pinned_commit", "")
            assert len(sha) == 40 and all(c in "0123456789abcdef" for c in sha)
    assert counts == {"deepcad": 500, "freecad_library": 300, "fusion360_gallery": 200}
