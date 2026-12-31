"""Dataset fetcher safety tests: pinned commits, rate-limit guard, .7z cleanup, SHA-256."""

from __future__ import annotations

import hashlib
import json
import tarfile
from pathlib import Path
from unittest.mock import patch

import pytest

from crosscad_bench.datasets import (
    ChecksumMismatchError,
    FetchError,
    FetchRateLimitedError,
)
from crosscad_bench.datasets.common import sniff_payload_bytes, verify_sha256
from crosscad_bench.datasets.deepcad import fetch_deepcad_items
from crosscad_bench.datasets.freecad_library import build_raw_url, validate_pinned_commit
from crosscad_bench.datasets.fusion360_gallery import fetch_fusion360_items


def test_freecad_library_rejects_floating_branch() -> None:
    with pytest.raises(FetchError):
        validate_pinned_commit("master")
    with pytest.raises(FetchError):
        validate_pinned_commit("main")
    sha = "a" * 40
    assert build_raw_url(sha, "Parts/bolt.FCStd").endswith(f"/{sha}/Parts/bolt.FCStd")


def test_sniff_payload_rejects_html_quota_page() -> None:
    html = b"<!DOCTYPE html><html><body>Google Drive - Quota exceeded</body></html>"
    with pytest.raises(FetchRateLimitedError) as exc_info:
        sniff_payload_bytes(html, "json", source_label="gdrive")
    assert exc_info.value.code == "FETCH_RATE_LIMITED"


def test_verify_sha256_rejects_tampered_file(tmp_path: Path) -> None:
    fp = tmp_path / "sample.json"
    fp.write_text('{"ok": true}\n', encoding="utf-8", newline="\n")
    with pytest.raises(ChecksumMismatchError):
        verify_sha256(fp, "0" * 64)


def test_deepcad_tier1_local_tar_member(tmp_path: Path) -> None:
    payload = b'{"entities": {}, "sequence": []}\n'
    sha = hashlib.sha256(payload).hexdigest()
    local_dir = tmp_path / "local_mirror"
    local_dir.mkdir()
    tar_path = local_dir / "cad_json.tar.gz"
    src_file = tmp_path / "00010245.json"
    src_file.write_bytes(payload)
    with tarfile.open(tar_path, "w:gz") as tf:
        tf.add(src_file, arcname="cad_json/0001/00010245.json")

    item = {
        "dataset": "deepcad",
        "item_id": "dc_00010245",
        "license": "academic-onshape-terms",
        "fetch_mode": "mirror_or_hf_tar_member",
        "source_ref": "AI4Manufacturing/deepcad",
        "archive_member": "cad_json/0001/00010245.json",
        "sha256": sha,
    }
    cache_dir = tmp_path / "cache"
    res = fetch_deepcad_items([item], cache_dir, local_archive_dir=local_dir)
    assert res["dc_00010245"].read_bytes() == payload


def test_deepcad_raises_fetch_rate_limited_on_html_fallback(tmp_path: Path) -> None:
    item = {
        "dataset": "deepcad",
        "item_id": "dc_limited",
        "license": "academic-onshape-terms",
        "fetch_mode": "mirror_or_hf_tar_member",
        "source_ref": "AI4Manufacturing/deepcad",
        "archive_member": "cad_json/0001/00019999.json",
        "fallback_url": "https://example.invalid/cad_json/00019999.json",
        "sha256": "f" * 64,
    }
    html = b"<html><title>Too many requests</title>quota exceeded</html>"
    with patch("crosscad_bench.datasets.deepcad.download_bytes", return_value=html):
        with pytest.raises(FetchRateLimitedError) as exc_info:
            fetch_deepcad_items([item], tmp_path / "cache")
    assert exc_info.value.code == "FETCH_RATE_LIMITED"


def test_fusion360_deletes_temp_7z_after_extract(tmp_path: Path) -> None:
    payload = json.dumps({"entities": {}, "timeline": []}).encode("utf-8") + b"\n"
    sha = hashlib.sha256(payload).hexdigest()
    item = {
        "dataset": "fusion360_gallery",
        "item_id": "f360_test",
        "license": "CC-BY-NC-4.0",
        "fetch_mode": "s3_archive_member",
        "source_ref": "https://fusion-360-gallery-dataset.s3.us-west-2.amazonaws.com/reconstruction/r1.0.0/r1.0.0_0001.7z",
        "archive_member": "r1.0.0/00001_0001.json",
        "sha256": sha,
    }
    fake_7z = b"7z\xbc\xaf\x27\x1c" + b"\x00" * 64
    seen_archive_paths: list[Path] = []

    def fake_download(url: str, dest_path: Path, **kwargs: object) -> Path:
        dest_path.write_bytes(fake_7z)
        return dest_path

    def fake_extract(archive_path: Path, members: list[str], dest_dir: Path) -> None:
        seen_archive_paths.append(archive_path)
        target = dest_dir / members[0]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)

    with (
        patch("crosscad_bench.datasets.fusion360_gallery.download_to_file", side_effect=fake_download),
        patch("crosscad_bench.datasets.fusion360_gallery._extract_archive_members", side_effect=fake_extract),
    ):
        res = fetch_fusion360_items([item], tmp_path / "cache")

    assert res["f360_test"].read_bytes() == payload
    assert seen_archive_paths and not seen_archive_paths[0].exists()
