"""Tests for 4-bucket triage classifier, dual denominators, and zero-clock-drift reports."""

from __future__ import annotations

from pathlib import Path

from crosscad_bench.triage import (
    CAT_A,
    CAT_B,
    CAT_C,
    CAT_D,
    CAT_INFRA,
    CAT_PASS,
    build_summary,
    classify_record,
    cluster_a_candidates,
    render_summary_markdown,
    write_report_bundle,
)


def _sample_records() -> list[dict]:
    return [
        {
            "item_id": "ok_1",
            "dataset": "deepcad",
            "s1_transpiled": True,
            "s2_l0_valid": True,
            "s3_l2_compiled": True,
            "s4_l3_reloaded_match": True,
            "node_types": {"sketch": 1, "extrude": 1},
        },
        {
            "item_id": "gap_a_1",
            "dataset": "deepcad",
            "s1_transpiled": False,
            "s2_l0_valid": False,
            "s3_l2_compiled": False,
            "s4_l3_reloaded_match": False,
            "error_stage": "S1_transpile",
            "error_code": "two_sides_asymmetric_extrude",
        },
        {
            "item_id": "gap_b_1",
            "dataset": "fusion360_gallery",
            "s1_transpiled": False,
            "s2_l0_valid": False,
            "s3_l2_compiled": False,
            "s4_l3_reloaded_match": False,
            "error_stage": "S1_transpile",
            "error_code": "unsupported_fusion_feature",
        },
        {
            "item_id": "gap_c_1",
            "dataset": "freecad_library",
            "s1_transpiled": True,
            "s2_l0_valid": True,
            "s3_l2_compiled": True,
            "s4_l3_reloaded_match": False,
            "error_stage": "S4_l3",
            "error_code": "TIMEOUT",
        },
        {
            "item_id": "dirty_1",
            "dataset": "freecad_library",
            "s1_transpiled": False,
            "s2_l0_valid": False,
            "s3_l2_compiled": False,
            "s4_l3_reloaded_match": False,
            "error_stage": "S1_transpile",
            "error_code": "dead_brep_only",
        },
        {
            "item_id": "rate_lim_1",
            "dataset": "deepcad",
            "s1_transpiled": False,
            "s2_l0_valid": False,
            "s3_l2_compiled": False,
            "s4_l3_reloaded_match": False,
            "error_stage": "S0_fetch",
            "error_code": "FETCH_RATE_LIMITED",
        },
    ]


def test_classifier_assigns_exact_buckets() -> None:
    recs = _sample_records()
    got = {r["item_id"]: classify_record(r) for r in recs}
    assert got["ok_1"] == CAT_PASS
    assert got["gap_a_1"] == CAT_A
    assert got["gap_b_1"] == CAT_B
    assert got["gap_c_1"] == CAT_C
    assert got["dirty_1"] == CAT_D
    # Critical governance rule: rate limits must NEVER be classified as A_protocol_semantic
    assert got["rate_lim_1"] == CAT_INFRA


def test_report_dual_denominators_and_zero_clock_drift(tmp_path: Path) -> None:
    recs = _sample_records()
    s1 = build_summary(recs)
    s2 = build_summary(list(reversed(recs)))
    assert s1 == s2
    assert s1["totals"] == {"raw_total": 6, "dirty_excluded": 1, "clean_total": 5}
    assert s1["funnel"]["s4_l3_reloaded_match"]["passed"] == 1
    assert s1["funnel"]["s4_l3_reloaded_match"]["clean_total"] == 5

    md1 = render_summary_markdown(s1)
    md2 = render_summary_markdown(s2)
    assert md1 == md2
    assert "D_dirty_source_data" in md1
    assert "two_sides_asymmetric_extrude" in md1

    write_report_bundle(recs, out_md=tmp_path / "m.md", out_dir=tmp_path / "bundle")
    assert (tmp_path / "m.md").read_bytes() == (tmp_path / "bundle" / "SUMMARY.md").read_bytes()
    assert (tmp_path / "bundle" / "node_coverage.json").is_file()
    assert (tmp_path / "bundle" / "triage_A_candidates.json").is_file()


def test_cluster_a_candidates_top_k() -> None:
    recs = _sample_records()
    clusters = cluster_a_candidates(recs, top_k=5)
    assert len(clusters) == 1
    assert clusters[0]["error_code"] == "two_sides_asymmetric_extrude"
    assert clusters[0]["count"] == 1
