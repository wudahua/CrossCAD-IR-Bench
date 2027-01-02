"""Regression tests for BENCH-M7 (Profile 1.5.0 auto-profile L0 gate & adoption telemetry)."""

from __future__ import annotations

from crosscad_bench.runners.l0_l2_gate import extract_profile15_metrics, run_l0_gate
from crosscad_bench.triage import build_summary, render_summary_markdown


def _sample_v15_graph() -> dict:
    return {
        "schema_version": "crosscad-ir/1.5",
        "units": "meters",
        "extrude_direction_basis": "sketch_frame",
        "nodes": [
            {
                "id": "sk_1",
                "type": "sketch",
                "ref": {"plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]}},
                "frame": {"origin": [0.0, 0.0, 0.0], "xdir": [1.0, 0.0, 0.0], "ydir": [0.0, 1.0, 0.0]},
                "profile": [
                    {"eid": "l1", "kind": "line", "x1": 0.0, "y1": 0.0, "x2": 0.04, "y2": 0.0},
                    {"eid": "l2", "kind": "line", "x1": 0.04, "y1": 0.0, "x2": 0.04, "y2": 0.03},
                    {"eid": "l3", "kind": "line", "x1": 0.04, "y1": 0.03, "x2": 0.0, "y2": 0.03},
                    {"eid": "l4", "kind": "line", "x1": 0.0, "y1": 0.03, "x2": 0.0, "y2": 0.0},
                ],
                "constraints": [
                    {"type": "coincident", "refs": [{"virtual_sharp": {"eid1": "l1", "eid2": "l2"}}, {"eid": "l1", "at": "end"}]},
                ],
                "dimensions": [],
                "intent_summary": {
                    "source_constraint_count": 1,
                    "source_dimension_count": 0,
                    "dropped_external_relations": 0,
                },
            },
            {
                "id": "ex_1",
                "type": "extrude",
                "sketch": "sk_1",
                "operation": "boss",
                "end": "blind",
                "depth": 0.01,
                "end2": "blind",
                "depth2": 0.005,
            },
            {
                "id": "fl_1",
                "type": "fillet",
                "radius": 0.002,
                "edges": [
                    {
                        "near": [0.04, 0.015, 0.01],
                        "full_loop": True,
                        "adjacent_normals": [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]],
                    }
                ],
            },
        ],
    }


def test_run_l0_gate_auto_selects_profile_15_and_stays_strict() -> None:
    graph = _sample_v15_graph()
    res = run_l0_gate(graph, strict_intent=True, strict_fields=True)
    assert res["ok"] is True, res
    assert res["schema_version"] == "crosscad-ir/1.5"
    assert str(res["profile_version"]).startswith("1.5")

    bad = _sample_v15_graph()
    bad["x_undeclared_vendor_baz"] = True
    res_bad = run_l0_gate(bad, strict_intent=True, strict_fields=True)
    assert res_bad["ok"] is False
    assert any(e.get("code") == "UNDECLARED_VENDOR_FIELD" for e in res_bad["errors"])


def test_run_l0_gate_auto_selects_profile_14_for_legacy_graph() -> None:
    graph = {
        "schema_version": "crosscad-ir/1.4",
        "units": "meters",
        "extrude_direction_basis": "sketch_frame",
        "nodes": [
            {
                "id": "sk_1",
                "type": "sketch",
                "ref": {"plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]}},
                "frame": {"origin": [0.0, 0.0, 0.0], "xdir": [1.0, 0.0, 0.0], "ydir": [0.0, 1.0, 0.0]},
                "profile": [{"kind": "rectangle", "cx": 0.02, "cy": 0.015, "width": 0.04, "height": 0.03}],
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
    res = run_l0_gate(graph, strict_intent=True, strict_fields=True)
    assert res["ok"] is True, res
    assert str(res["profile_version"]).startswith("1.4")


def test_extract_profile15_metrics_counts_all_features() -> None:
    graph = _sample_v15_graph()
    graph["nodes"].insert(
        0,
        {
            "id": "base_1",
            "type": "base_brep",
            "step_file": "base.step",
            "step_sha256": "0" * 64,
            "step_units": "meters",
        },
    )
    graph["nodes"][2]["draft_angle"] = 0.05
    graph["nodes"][2]["region_anchors"] = [{"point_2d": [0.02, 0.015]}]
    m = extract_profile15_metrics(graph)
    assert m == {
        "schema_version": "crosscad-ir/1.5",
        "is_schema_15": True,
        "virtual_sharp_refs": 1,
        "edge_anchor_full_loop": 1,
        "edge_anchor_adjacent_normals": 1,
        "extrude_two_sided": 1,
        "extrude_draft_outer_cut": 1,
        "extrude_region_anchors": 1,
        "base_brep_nodes": 1,
    }


def test_profile15_adoption_aggregation_and_conditional_markdown() -> None:
    rec_zero = {
        "item_id": "m1",
        "dataset": "synthetic_mit",
        "s1_transpiled": True,
        "s2_l0_valid": True,
        "s3_l2_compiled": True,
        "s4_l3_reloaded_match": True,
        "profile15_features": extract_profile15_metrics({"schema_version": "crosscad-ir/1.4", "nodes": []}),
    }
    s_zero = build_summary([rec_zero])
    md_zero = render_summary_markdown(s_zero)
    assert "## Profile 1.5.0 Feature Adoption" not in md_zero

    rec_v15 = {
        "item_id": "fc_1",
        "dataset": "freecad_library",
        "s1_transpiled": True,
        "s2_l0_valid": True,
        "s3_l2_compiled": True,
        "s4_l3_reloaded_match": True,
        "profile15_features": extract_profile15_metrics(_sample_v15_graph()),
    }
    s1 = build_summary([rec_zero, rec_v15])
    s2 = build_summary([rec_v15, rec_zero])
    assert s1 == s2
    p15 = s1["profile15_adoption"]
    assert p15["models_schema_15"] == 1
    assert p15["models_schema_15_s4_passed"] == 1
    assert p15["virtual_sharp_refs"] == 1
    assert p15["edge_anchor_full_loop"] == 1
    assert p15["edge_anchor_adjacent_normals"] == 1
    assert p15["extrude_two_sided"] == 1

    md_v15 = render_summary_markdown(s1)
    assert "## Profile 1.5.0 Feature Adoption" in md_v15
    assert "`P0-3` `virtual_sharp` refs" in md_v15
