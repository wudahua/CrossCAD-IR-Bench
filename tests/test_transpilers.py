"""Transpiler unit tests for DeepCAD, Fusion 360 Gallery, and fcstd_roundtrip."""

from __future__ import annotations

import json
import math
from pathlib import Path
from unittest.mock import patch

import crosscad_ir as cx
import pytest

from crosscad_bench.transpilers import (
    DirtySourceDataError,
    ProtocolSemanticGapError,
    TranspilerGapError,
    run_fcstd_roundtrip,
    transpile_deepcad,
    transpile_fusion360,
)
from crosscad_bench.transpilers.deepcad_to_ir14 import euler_to_frame


def _rect_deepcad_sketch(hx: float = 0.2, hy: float = 0.15) -> dict:
    return {
        "type": "Sketch",
        "transform": {"origin": {"x": 0.0, "y": 0.0, "z": 0.0}, "theta": 0.3, "phi": 0.4, "gamma": -0.2},
        "profiles": {
            "p1": {
                "loops": [
                    {
                        "profile_curves": [
                            {"type": "Line3D", "start_point": {"x": -hx, "y": -hy}, "end_point": {"x": hx, "y": -hy}},
                            {"type": "Line3D", "start_point": {"x": hx, "y": -hy}, "end_point": {"x": hx, "y": hy}},
                            {"type": "Line3D", "start_point": {"x": hx, "y": hy}, "end_point": {"x": -hx, "y": hy}},
                            {"type": "Line3D", "start_point": {"x": -hx, "y": hy}, "end_point": {"x": -hx, "y": -hy}},
                        ]
                    }
                ]
            }
        },
    }


def test_euler_frame_is_orthonormal() -> None:
    fr = euler_to_frame(0.7, -0.5, 1.1, origin_m=(0.01, -0.02, 0.03))
    x, y = fr["xdir"], fr["ydir"]
    assert abs(math.sqrt(sum(c * c for c in x)) - 1.0) <= 1e-6
    assert abs(math.sqrt(sum(c * c for c in y)) - 1.0) <= 1e-6
    assert abs(sum(a * b for a, b in zip(x, y))) <= 1e-6


def test_deepcad_two_sides_standalone_split_passes_l0() -> None:
    cad = {
        "entities": {
            "sk1": _rect_deepcad_sketch(),
            "ex1": {
                "type": "ExtrudeFeature",
                "profiles": [{"sketch": "sk1", "profile": "p1"}],
                "operation": "NewBodyFeatureOperation",
                "extent_type": "TwoSidesFeatureExtentType",
                "extent_one": {"distance": {"value": 0.1}},
                "extent_two": {"distance": {"value": 0.25}},
            },
        },
        "sequence": [{"entity": "sk1", "type": "Sketch"}, {"entity": "ex1", "type": "ExtrudeFeature"}],
    }
    graph, meta = transpile_deepcad(cad)
    assert meta["scale_to_m"] == 0.1
    assert meta["two_sides_splits"] == 1
    assert cx.validate(graph, profile="1.4").ok


def test_deepcad_two_sides_cut_classified_as_protocol_gap() -> None:
    cad = {
        "entities": {
            "sk1": _rect_deepcad_sketch(),
            "ex1": {
                "type": "ExtrudeFeature",
                "profiles": [{"sketch": "sk1", "profile": "p1"}],
                "operation": "NewBodyFeatureOperation",
                "extent_type": "OneSideFeatureExtentType",
                "extent_one": {"distance": {"value": 0.2}},
            },
            "sk2": _rect_deepcad_sketch(0.05, 0.05),
            "ex2": {
                "type": "ExtrudeFeature",
                "profiles": [{"sketch": "sk2", "profile": "p1"}],
                "operation": "CutFeatureOperation",
                "extent_type": "TwoSidesFeatureExtentType",
                "extent_one": {"distance": {"value": 0.05}},
                "extent_two": {"distance": {"value": 0.12}},
            },
        },
        "sequence": [
            {"entity": "sk1", "type": "Sketch"},
            {"entity": "ex1", "type": "ExtrudeFeature"},
            {"entity": "sk2", "type": "Sketch"},
            {"entity": "ex2", "type": "ExtrudeFeature"},
        ],
    }
    with pytest.raises(ProtocolSemanticGapError) as exc_info:
        transpile_deepcad(cad)
    assert exc_info.value.subcode == "two_sides_asymmetric_extrude"
    assert exc_info.value.category == "A_protocol_semantic"


def test_deepcad_degenerate_line_classified_as_dirty() -> None:
    cad = {
        "entities": {
            "sk1": {
                "type": "Sketch",
                "transform": {},
                "profiles": {
                    "p1": {
                        "loops": [
                            {
                                "profile_curves": [
                                    {"type": "Line3D", "start_point": {"x": 0.0, "y": 0.0}, "end_point": {"x": 0.0, "y": 0.0}}
                                ]
                            }
                        ]
                    }
                },
            },
            "ex1": {
                "type": "ExtrudeFeature",
                "profiles": [{"sketch": "sk1"}],
                "operation": "NewBodyFeatureOperation",
                "extent_type": "OneSideFeatureExtentType",
                "extent_one": {"distance": {"value": 0.2}},
            },
        },
        "sequence": [{"entity": "sk1", "type": "Sketch"}, {"entity": "ex1", "type": "ExtrudeFeature"}],
    }
    with pytest.raises(DirtySourceDataError) as exc_info:
        transpile_deepcad(cad)
    assert exc_info.value.category == "D_dirty_source_data"


def test_fusion360_intersect_emits_merge_result_false_and_combine() -> None:
    fusion = {
        "entities": {
            "sk1": {
                "type": "Sketch",
                "curves": {"c1": {"type": "SketchCircle", "center_point": {"x": 0, "y": 0}, "radius": 2.0}},
            },
            "ex1": {
                "type": "ExtrudeFeature",
                "profiles": [{"sketch": "sk1"}],
                "operation": "NewBodyFeatureOperation",
                "extent_type": "OneSideFeatureExtentType",
                "extent_one": {"distance": {"value": 2.0}},
            },
            "sk2": {
                "type": "Sketch",
                "curves": {"c1": {"type": "SketchCircle", "center_point": {"x": 1.0, "y": 0}, "radius": 2.0}},
            },
            "ex2": {
                "type": "ExtrudeFeature",
                "profiles": [{"sketch": "sk2"}],
                "operation": "IntersectFeatureOperation",
                "extent_type": "OneSideFeatureExtentType",
                "extent_one": {"distance": {"value": 2.0}},
            },
        },
        "timeline": [{"entity": "sk1"}, {"entity": "ex1"}, {"entity": "sk2"}, {"entity": "ex2"}],
    }
    graph, meta = transpile_fusion360(fusion)
    assert meta["scale_to_m"] == 0.01
    assert graph["nodes"][-2]["merge_result"] is False
    assert graph["nodes"][-1]["type"] == "combine"
    assert graph["nodes"][-1]["combine_type"] == "common"
    assert cx.validate(graph, profile="1.4").ok


def test_fusion360_unmapped_feature_raises_transpiler_gap() -> None:
    fusion = {
        "entities": {"f1": {"type": "LoftFeature"}},
        "timeline": [{"entity": "f1"}],
    }
    with pytest.raises(TranspilerGapError) as exc_info:
        transpile_fusion360(fusion)
    assert exc_info.value.category == "B_transpiler_or_exporter"


def test_fcstd_roundtrip_flags_dead_brep_only(tmp_path: Path) -> None:
    fake = tmp_path / "dead.FCStd"
    fake.write_bytes(b"PK\x03\x04dummy")
    with (
        patch("crosscad_bench.transpilers.fcstd_roundtrip.resolve_freecadcmd", return_value=["freecadcmd"]),
        patch(
            "crosscad_bench.transpilers.fcstd_roundtrip.probe_fcstd_source",
            return_value={"dead_brep_only": True, "object_count": 1},
        ),
    ):
        with pytest.raises(DirtySourceDataError) as exc_info:
            run_fcstd_roundtrip(fake)
    assert exc_info.value.subcode == "dead_brep_only"


def test_thicken_side_omitted_warning_is_surfaced_by_l0_gate() -> None:
    from crosscad_bench.runners import run_l0_gate

    graph = {
        "schema_version": "crosscad-ir/1.4",
        "units": "meters",
        "extrude_direction_basis": "sketch_frame",
        "nodes": [
            {
                "id": "sk_1",
                "type": "sketch",
                "ref": {"datum": "front"},
                "frame": {"origin": [0, 0, 0], "xdir": [1, 0, 0], "ydir": [0, 1, 0]},
                "profile": [{"kind": "rectangle", "cx": 0, "cy": 0, "width": 0.04, "height": 0.04}],
            },
            {"id": "sf_1", "type": "surface_planar", "sketch": "sk_1"},
            {"id": "thk_1", "type": "thicken", "surface": "sf_1", "thickness": 0.003},
        ],
    }
    res = run_l0_gate(graph)
    assert res["ok"]
    assert "THICKEN_SIDE_OMITTED" in res["self_heal_warnings"]
    # Keep json import check trivial for generated synthetic fixture syntax
    assert json.loads(json.dumps(graph))["schema_version"] == "crosscad-ir/1.4"
