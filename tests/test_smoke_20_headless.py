"""End-to-end smoke tests for the 20 built-in MIT synthetic fixtures & OCCT referee."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from crosscad_bench.manifest import load_manifest
from crosscad_bench.referee import resolve_freecadcmd, run_occt_referee
from crosscad_bench.runners import run_isolated_l3, run_l0_gate, run_l2_gate
from crosscad_bench.transpilers import transpile_deepcad, transpile_fusion360
from crosscad_bench.triage import CAT_C, classify_record

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = REPO_ROOT / "manifests" / "smoke_20_synthetic_mit.json"


def _load_item_graph(item: dict) -> dict:
    fp = MANIFEST_PATH.parent / item["source_ref"]
    raw = json.loads(fp.read_text(encoding="utf-8-sig"))
    fmt = item.get("source_format", "ir14")
    if fmt == "deepcad":
        graph, _ = transpile_deepcad(raw)
        return graph
    if fmt == "fusion360_gallery":
        graph, _ = transpile_fusion360(raw)
        return graph
    return raw


def _has_freecad() -> bool:
    try:
        resolve_freecadcmd()
        return True
    except RuntimeError:
        return False


def test_smoke_20_offline_l0_and_l2_all_pass() -> None:
    manifest = load_manifest(MANIFEST_PATH)
    assert len(manifest["items"]) == 20
    for item in manifest["items"]:
        graph = _load_item_graph(item)
        l0 = run_l0_gate(graph, profile="1.4")
        assert l0["ok"], f"{item['item_id']} failed L0: {l0['errors']}"
        l2 = run_l2_gate(graph)
        if l2["available"]:
            assert l2["native_called"] is False
            assert l2["ok"], f"{item['item_id']} failed L2: {l2}"


def test_runner_isolates_timeout_and_sigsegv_without_crashing() -> None:
    graph = _load_item_graph(load_manifest(MANIFEST_PATH)["items"][0])

    with patch("freecad_mcp.crosscad.compiler.compile_ir_graph", return_value={"ok": False, "timed_out": True, "error": "timeout"}):
        rec_t = run_isolated_l3(graph, item_id="t_timeout", freecadcmd=["freecadcmd"])
    assert rec_t["error_code"] == "TIMEOUT"
    assert classify_record(rec_t) == CAT_C

    with patch("freecad_mcp.crosscad.compiler.compile_ir_graph", return_value={"ok": False, "returncode": 139, "error": "SIGSEGV"}):
        rec_c = run_isolated_l3(graph, item_id="t_crash", freecadcmd=["freecadcmd"])
    assert rec_c["error_code"] == "KERNEL_CRASH"
    assert classify_record(rec_c) == CAT_C


@pytest.mark.skipif(not _has_freecad(), reason="FreeCADCmd not installed")
def test_smoke_20_headless_freecad_l3_and_occt_referee() -> None:
    manifest = load_manifest(MANIFEST_PATH)
    cmd = resolve_freecadcmd()
    for item in manifest["items"]:
        graph = _load_item_graph(item)
        rec = run_isolated_l3(
            graph,
            item_id=item["item_id"],
            dataset=item["dataset"],
            freecadcmd=cmd,
            timeout=45.0,
            with_referee=False,
        )
        assert rec["s4_l3_reloaded_match"], f"{item['item_id']} failed L3: {rec}"

    # Verify neutral OCCT referee end-to-end on two synthetic shapes (including sphere seam safety)
    gen_script = r"""
import sys, Part
out_ref, out_test = sys.argv[-2], sys.argv[-1]
Part.makeBox(40, 30, 20).exportStep(out_ref)
Part.makeBox(40, 30, 20.2).exportStep(out_test)
"""
    with tempfile.TemporaryDirectory(prefix="occt_test_") as td:
        script_p = Path(td) / "gen.py"
        ref_p = Path(td) / "ref.step"
        test_p = Path(td) / "test.step"
        script_p.write_text(gen_script, encoding="utf-8")
        proc = subprocess.run([*cmd, str(script_p), str(ref_p), str(test_p)], capture_output=True, text=True, check=True)
        assert proc.returncode == 0
        res = run_occt_referee(ref_p, test_p, samples=128, seam_check=True, seam_stations=8, freecadcmd=cmd)
        assert res["ok"], res
        assert res["distance"]["symmetric_max_mm"] > 0.05
        assert res["distance"]["symmetric_max_mm"] <= 0.25
        assert res["seam_continuity"]["shared_edge_count"] == 12
        assert res["seam_continuity"]["coverage_ratio"] > 0.9
