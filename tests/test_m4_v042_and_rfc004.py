"""M4 tests: v0.4.2 Part.Compound metrics, v0.4.1+ exporter diagnostics, and RFC-004 artifacts."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from crosscad_bench.referee import resolve_freecadcmd
from crosscad_bench.transpilers import (
    DirtySourceDataError,
    ProtocolSemanticGapError,
    TranspilerGapError,
    run_fcstd_roundtrip,
)
from crosscad_bench.triage import (
    CAT_A,
    CAT_B,
    CAT_D,
    build_summary,
    classify_record,
    count_unsupported_feature_types,
    render_summary_markdown,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _has_freecad() -> bool:
    try:
        resolve_freecadcmd()
        return True
    except RuntimeError:
        return False


def test_exporter_diagnostic_codes_route_to_exact_triage_buckets(tmp_path: Path) -> None:
    fake_fcstd = tmp_path / "wild.FCStd"
    fake_fcstd.write_bytes(b"PK\x03\x04dummy")
    probe_ok = {"dead_brep_only": False, "object_count": 1, "output_kind": "solid", "baseline": None}

    with (
        patch("crosscad_bench.transpilers.fcstd_roundtrip.resolve_freecadcmd", return_value=["freecadcmd"]),
        patch("crosscad_bench.transpilers.fcstd_roundtrip.probe_fcstd_source", return_value=probe_ok),
    ):
        with patch(
            "freecad_mcp.crosscad.exporter.export_fcstd_to_ir",
            return_value={"ok": False, "code": "GAP_BREP_ONLY_NO_FEATURE_TREE", "error": "dead brep"},
        ):
            with pytest.raises(DirtySourceDataError) as e_d:
                run_fcstd_roundtrip(fake_fcstd)
            assert e_d.value.subcode == "GAP_BREP_ONLY_NO_FEATURE_TREE"

        with patch(
            "freecad_mcp.crosscad.exporter.export_fcstd_to_ir",
            return_value={
                "ok": False,
                "code": "GAP_UNSUPPORTED_FEATURE_TREE",
                "error": "unsupported pocket",
                "unsupported_types": ["PartDesign::Pocket"],
            },
        ):
            with pytest.raises(TranspilerGapError) as e_b:
                run_fcstd_roundtrip(fake_fcstd)
            assert e_b.value.unsupported_types == ["PartDesign::Pocket"]

        with patch(
            "freecad_mcp.crosscad.exporter.export_fcstd_to_ir",
            return_value={
                "ok": False,
                "code": "GAP_UNSUPPORTED_FEATURE_TREE",
                "error": "unsupported ellipsoid",
                "unsupported_types": ["Part::Ellipsoid"],
            },
        ):
            with pytest.raises(ProtocolSemanticGapError) as e_a:
                run_fcstd_roundtrip(fake_fcstd)
            assert e_a.value.subcode == "fcstd_protocol_gap:Part::Ellipsoid"

    assert classify_record({"error_stage": "S1_transpile", "error_code": "GAP_BREP_ONLY_NO_FEATURE_TREE"}) == CAT_D
    assert classify_record({"error_stage": "S1_transpile", "error_code": "GAP_UNSUPPORTED_FEATURE_TREE"}) == CAT_B
    assert classify_record({"error_stage": "S1_transpile", "error_code": "fcstd_protocol_gap:Part::Ellipsoid"}) == CAT_A


def test_unsupported_feature_types_aggregation_and_markdown() -> None:
    recs = [
        {"item_id": "fc_1", "dataset": "freecad_library", "error_stage": "S1_transpile", "error_code": "GAP_UNSUPPORTED_FEATURE_TREE", "unsupported_types": ["PartDesign::Pocket", "PartDesign::Pad"]},
        {"item_id": "fc_2", "dataset": "freecad_library", "error_stage": "S1_transpile", "error_code": "GAP_UNSUPPORTED_FEATURE_TREE", "unsupported_types": ["PartDesign::Pocket"]},
    ]
    agg = count_unsupported_feature_types(recs)
    assert agg[0]["type_id"] == "PartDesign::Pocket"
    assert agg[0]["count"] == 2
    md = render_summary_markdown(build_summary(recs))
    assert "## Unsupported Feature Tree Types (`FreeCAD-library`)" in md
    assert "PartDesign::Pocket" in md


@pytest.mark.skipif(not _has_freecad(), reason="FreeCADCmd not installed")
def test_v042_disjoint_multisolid_compound_reload_and_baseline() -> None:
    from freecad_mcp.crosscad.compiler import compile_ir_graph

    graph = {
        "schema_version": "crosscad-ir/1.4",
        "units": "meters",
        "extrude_direction_basis": "sketch_frame",
        "nodes": [
            {
                "id": "sk_1",
                "type": "sketch",
                "ref": {"datum": "front"},
                "frame": {"origin": [0.0, 0.0, 0.0], "xdir": [1.0, 0.0, 0.0], "ydir": [0.0, 1.0, 0.0]},
                "profile": [{"kind": "rectangle", "cx": -0.02, "cy": 0.0, "width": 0.01, "height": 0.01}],
            },
            {"id": "ex_1", "type": "extrude", "sketch": "sk_1", "operation": "boss", "end": "blind", "depth": 0.01, "reversed": False},
            {
                "id": "sk_2",
                "type": "sketch",
                "ref": {"datum": "front"},
                "frame": {"origin": [0.0, 0.0, 0.0], "xdir": [1.0, 0.0, 0.0], "ydir": [0.0, 1.0, 0.0]},
                "profile": [{"kind": "rectangle", "cx": 0.02, "cy": 0.0, "width": 0.01, "height": 0.01}],
            },
            {"id": "ex_2", "type": "extrude", "sketch": "sk_2", "operation": "boss", "end": "blind", "depth": 0.01, "reversed": False},
        ],
    }
    with tempfile.TemporaryDirectory() as td:
        res = compile_ir_graph(graph, Path(td) / "disjoint.FCStd", timeout=30.0)
    assert res["ok"], res
    assert res["verify_mode"] == "final_reload"
    bl = res["baseline"]
    assert abs(bl["volume_m3"] - 2.0e-6) < 1e-10
    assert abs(bl["center_of_mass_m"][0]) < 1e-9
    assert isinstance(bl.get("inertia_com_kg_m2"), dict)


def test_rfc004_candidate_fixtures_are_clean_mit_json() -> None:
    cand_dir = REPO_ROOT / "manifests" / "rfc004_candidates"
    files = sorted(cand_dir.glob("cand_*.json"))
    assert len(files) >= 2
    for fp in files:
        data = json.loads(fp.read_text(encoding="utf-8"))
        assert data["license"] == "MIT"
        assert data["provenance"] == "independent_synthetic_zero_external_lineage"
