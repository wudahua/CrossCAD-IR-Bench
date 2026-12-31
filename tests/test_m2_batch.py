"""M2 tests: streaming downloads, HF Fusion row parsing, parts JSON transpiler, and sample_300."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path
from unittest.mock import patch

import crosscad_ir as cx
import pytest

from crosscad_bench.datasets.common import FetchRateLimitedError, download_to_file
from crosscad_bench.datasets.fusion360_gallery import (
    _normalize_hf_fusion_row,
    fetch_fusion360_items,
)
from crosscad_bench.manifest import load_manifest
from crosscad_bench.transpilers import (
    ProtocolSemanticGapError,
    transpile_deepcad,
    transpile_fusion360,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class _FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, *, status: int = 200, content_type: str = "application/octet-stream") -> None:
        super().__init__(data)
        self.status = status
        self.headers = {"Content-Type": content_type}

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def test_download_to_file_streams_and_rejects_html(tmp_path: Path) -> None:
    good = b"PK\x03\x04" + b"X" * 1024
    dest = tmp_path / "good.zip"
    with patch("urllib.request.urlopen", return_value=_FakeResponse(good)):
        download_to_file("https://example.invalid/good.zip", dest, expected_kind="archive", chunk_size=128)
    assert dest.read_bytes() == good

    bad = b"<!DOCTYPE html><html>quota exceeded</html>"
    dest_bad = tmp_path / "bad.zip"
    with patch("urllib.request.urlopen", return_value=_FakeResponse(bad, content_type="text/html")):
        with pytest.raises(FetchRateLimitedError):
            download_to_file("https://example.invalid/bad.zip", dest_bad, expected_kind="archive")
    assert not dest_bad.exists()


def test_fusion360_zip_extract_deletes_temp_archive(tmp_path: Path) -> None:
    member_bytes = b'{"parts": {}}\n'
    sha = hashlib.sha256(member_bytes).hexdigest()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("r1.0.1/00001_0001.json", member_bytes)
    zip_bytes = buf.getvalue()

    item = {
        "dataset": "fusion360_gallery",
        "item_id": "f360_zip_test",
        "license": "CC-BY-NC-4.0",
        "fetch_mode": "s3_archive_member",
        "source_ref": "https://example.invalid/r1.0.1.zip",
        "archive_member": "r1.0.1/00001_0001.json",
        "sha256": sha,
    }
    with patch("urllib.request.urlopen", return_value=_FakeResponse(zip_bytes)):
        res = fetch_fusion360_items([item], tmp_path / "cache")
    assert res["f360_zip_test"].read_bytes() == member_bytes
    assert not list((tmp_path / "cache").rglob("*.zip"))


def test_fusion360_hf_row_normalization_and_fetch(tmp_path: Path) -> None:
    desc_dict = {"parts": {"part_1": {"sketch": {}, "extrusion": {}}}}
    row = {"uid": "100155_test", "json_desc": repr(desc_dict)}
    norm = _normalize_hf_fusion_row(row)
    assert json.loads(norm) == desc_dict
    sha = hashlib.sha256(norm).hexdigest()

    fake_api = json.dumps({"rows": [{"row_idx": 42, "row": row}]}).encode("utf-8")
    item = {
        "dataset": "fusion360_gallery",
        "item_id": "f360_hf_42",
        "license": "CC-BY-NC-4.0",
        "fetch_mode": "hf_datasets_server_row",
        "source_ref": "chandar-lab/Fusion360-ds",
        "split": "validation",
        "row_index": 42,
        "archive_member": "100155_test.json",
        "sha256": sha,
    }
    with patch("crosscad_bench.datasets.fusion360_gallery.download_bytes", return_value=fake_api):
        res = fetch_fusion360_items([item], tmp_path / "cache")
    assert json.loads(res["f360_hf_42"].read_text(encoding="utf-8")) == desc_dict


def test_parts_json_transpiler_deepcad_and_fusion() -> None:
    parts_doc = {
        "parts": {
            "part_1": {
                "coordinate_system": {"Euler Angles": [0.0, 0.0, 90.0], "Translation Vector": [0.0, 0.0, 0.0]},
                "sketch": {
                    "face_1": {
                        "loop_1": {
                            "line_1": {"Start Point": [0.0, 0.0], "End Point": [0.5, 0.0]},
                            "line_2": {"Start Point": [0.5, 0.0], "End Point": [0.5, 0.3]},
                            "line_3": {"Start Point": [0.5, 0.3], "End Point": [0.0, 0.3]},
                            "line_4": {"Start Point": [0.0, 0.3], "End Point": [0.0, 0.0]},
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
    g_dc, m_dc = transpile_deepcad(parts_doc)
    assert m_dc["schema_variant"] == "parts_json"
    assert cx.validate(g_dc, profile="1.4").ok

    g_fu, m_fu = transpile_fusion360(parts_doc)
    assert m_fu["source_format"] == "fusion360_gallery"
    assert cx.validate(g_fu, profile="1.4").ok


def test_parts_json_multi_face_expands_losslessly_and_two_sides_cut_is_a_gap() -> None:
    multi_face = {
        "parts": {
            "part_1": {
                "coordinate_system": {"Euler Angles": [0.0, 0.0, 0.0], "Translation Vector": [0.0, 0.0, 0.0]},
                "sketch": {
                    "face_1": {"loop_1": {"circle_1": {"Center": [0.1, 0.1], "Radius": 0.05}}},
                    "face_2": {"loop_1": {"circle_1": {"Center": [0.5, 0.5], "Radius": 0.05}}},
                },
                "extrusion": {"extrude_depth_towards_normal": 0.1, "extrude_depth_opposite_normal": 0.0, "operation": "NewBodyFeatureOperation"},
            }
        }
    }
    graph, meta = transpile_deepcad(multi_face)
    assert meta["multi_face_expansions"] == 1
    assert len([n for n in graph["nodes"] if n["type"] == "extrude"]) == 2
    assert cx.validate(graph, profile="1.4").ok

    two_side_cut = {
        "parts": {
            "part_1": {
                "coordinate_system": {"Euler Angles": [0.0, 0.0, 0.0], "Translation Vector": [0.0, 0.0, 0.0]},
                "sketch": {"face_1": {"loop_1": {"circle_1": {"Center": [0.1, 0.1], "Radius": 0.1}}}},
                "extrusion": {"extrude_depth_towards_normal": 0.2, "extrude_depth_opposite_normal": 0.0, "operation": "NewBodyFeatureOperation"},
            },
            "part_2": {
                "coordinate_system": {"Euler Angles": [0.0, 0.0, 0.0], "Translation Vector": [0.0, 0.0, 0.0]},
                "sketch": {"face_1": {"loop_1": {"circle_1": {"Center": [0.1, 0.1], "Radius": 0.04}}}},
                "extrusion": {"extrude_depth_towards_normal": 0.05, "extrude_depth_opposite_normal": 0.12, "operation": "CutFeatureOperation"},
            },
        }
    }
    with pytest.raises(ProtocolSemanticGapError) as e2:
        transpile_deepcad(two_side_cut)
    assert e2.value.subcode == "two_sides_asymmetric_extrude"


def test_sample_300_manifest_quotas_and_pinned_commits() -> None:
    mp = REPO_ROOT / "manifests" / "sample_300_seed20261231.json"
    if not mp.is_file():
        pytest.skip("sample_300_seed20261231.json not generated yet")
    m = load_manifest(mp)
    assert m["seed"] == 20261231
    assert len(m["items"]) == 300
    counts: dict[str, int] = {}
    for it in m["items"]:
        counts[it["dataset"]] = counts.get(it["dataset"], 0) + 1
        if it["dataset"] == "freecad_library":
            sha = it.get("pinned_commit", "")
            assert len(sha) == 40 and all(c in "0123456789abcdef" for c in sha)
    assert counts == {"deepcad": 150, "freecad_library": 90, "fusion360_gallery": 60}
