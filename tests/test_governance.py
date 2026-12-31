"""Governance, license, zero-model-in-Git, and smoke manifest tests."""

from __future__ import annotations

import subprocess
from pathlib import Path

from crosscad_bench.manifest import compute_sha256, load_manifest

REPO_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_SUFFIXES = {
    ".fcstd", ".fcstd1", ".step", ".stp", ".brep",
    ".igs", ".iges", ".stl", ".smt", ".sat",
    ".7z", ".gz", ".tgz", ".zip", ".tar",
}


def test_required_governance_files_exist() -> None:
    for rel in (
        "LICENSE",
        "DATASET_LICENSES.md",
        "AGENTS.md",
        "README.md",
        "pyproject.toml",
        ".gitignore",
        ".gitattributes",
        "manifests/smoke_20_synthetic_mit.json",
    ):
        assert (REPO_ROOT / rel).is_file(), f"Missing required file: {rel}"


def test_license_is_mit_and_gitignore_blocks_external_models() -> None:
    lic = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in lic
    gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for token in (".cache/", "*.FCStd", "*.step", "*.brep"):
        assert token in gi


def test_agents_uses_bench_tag() -> None:
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "[FROM:BENCH]" in agents
    assert "collab-board" in agents


def test_no_forbidden_external_models_in_repo_tree() -> None:
    proc = subprocess.run(
        ["git", "ls-files"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    tracked = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    for rel in tracked:
        assert Path(rel).suffix.lower() not in FORBIDDEN_SUFFIXES, f"Forbidden tracked file: {rel}"


def test_smoke_20_manifest_integrity_and_sha256() -> None:
    mp = REPO_ROOT / "manifests" / "smoke_20_synthetic_mit.json"
    manifest = load_manifest(mp)
    assert manifest["seed"] == 20261231
    assert manifest["crosscad_ir_target"] == "1.4.2"
    assert len(manifest["items"]) == 20
    for item in manifest["items"]:
        assert item["dataset"] == "synthetic_mit"
        assert item["license"] == "MIT"
        fp = mp.parent / item["source_ref"]
        assert fp.is_file(), f"Missing fixture: {fp}"
        assert compute_sha256(fp, normalize_lf=True) == item["sha256"]
