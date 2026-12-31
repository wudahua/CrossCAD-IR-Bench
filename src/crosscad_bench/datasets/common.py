"""Shared dataset fetching utilities: error types, header sniffing, and SHA-256 verification."""

from __future__ import annotations

import hashlib
import os
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Literal

ExpectedKind = Literal["json", "fcstd", "archive", "any"]

_RATE_LIMIT_SNIPPETS = (
    b"<!doctype html",
    b"<html",
    b"quota exceeded",
    b"too many requests",
    b"google drive - virus scan warning",
    b"download quota",
    b"rate limit",
    b"<error>",
    b"accessdenied",
)


class FetchError(RuntimeError):
    """Base error for dataset fetch failures."""

    code: str = "FETCH_FAILED"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        if code:
            self.code = code


class FetchRateLimitedError(FetchError):
    """Raised when an upstream mirror returns HTML quota/rate-limit pages or HTTP 429/503."""

    code: str = "FETCH_RATE_LIMITED"


class ChecksumMismatchError(FetchError):
    """Raised when a downloaded payload does not match the manifest SHA-256."""

    code: str = "FETCH_CHECKSUM_MISMATCH"


def sniff_payload_bytes(data: bytes, expected_kind: ExpectedKind, *, source_label: str = "") -> None:
    """Validate payload magic bytes / structure and reject HTML quota or error pages."""
    if not data:
        raise FetchError(f"Empty payload from {source_label or 'source'}")
    head = data[:1024].lstrip().lower()
    for snippet in _RATE_LIMIT_SNIPPETS:
        if head.startswith(snippet) or (snippet in head and expected_kind in {"json", "fcstd", "archive"}):
            raise FetchRateLimitedError(
                f"FETCH_RATE_LIMITED: received HTML/error page instead of {expected_kind} "
                f"from {source_label or 'source'}"
            )
    if expected_kind == "fcstd":
        if not data.startswith(b"PK\x03\x04"):
            raise FetchError(
                f"Invalid .FCStd payload (missing ZIP magic PK\\x03\\x04) from {source_label or 'source'}"
            )
    elif expected_kind == "json":
        if not head or head[0:1] not in (b"{", b"["):
            raise FetchError(
                f"Invalid JSON payload (expected '{{' or '[') from {source_label or 'source'}"
            )
    elif expected_kind == "archive":
        # Support 7z, gzip, zip, tar (ustar) magic checks at least loosely
        valid_7z = data.startswith(b"7z\xbc\xaf\x27\x1c")
        valid_gz = data.startswith(b"\x1f\x8b")
        valid_zip = data.startswith(b"PK\x03\x04")
        valid_tar = len(data) > 262 and data[257:262] == b"ustar"
        if not (valid_7z or valid_gz or valid_zip or valid_tar):
            raise FetchError(
                f"Invalid archive payload magic bytes from {source_label or 'source'}"
            )


def sniff_payload_header(path: Path, expected_kind: ExpectedKind) -> None:
    """Read file prefix and validate magic bytes / reject HTML error pages."""
    p = Path(path)
    if not p.is_file():
        raise FetchError(f"Payload file missing: {p}")
    size = p.stat().st_size
    if size == 0:
        raise FetchError(f"Empty payload file: {p}")
    with p.open("rb") as fh:
        prefix = fh.read(1024)
    sniff_payload_bytes(prefix, expected_kind, source_label=str(p))


def verify_sha256(path: Path, expected_sha256: str, *, normalize_lf: bool = False) -> str:
    """Verify a file's SHA-256 against the expected hex digest."""
    raw = Path(path).read_bytes()
    if normalize_lf:
        raw = raw.replace(b"\r\n", b"\n")
    actual = hashlib.sha256(raw).hexdigest().lower()
    exp = expected_sha256.strip().lower()
    if actual != exp:
        raise ChecksumMismatchError(
            f"SHA-256 mismatch for {path}: expected {exp}, got {actual}"
        )
    return actual


def atomic_write_bytes(dest: Path, data: bytes) -> None:
    """Atomically write bytes to destination path."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp_name, dest)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def download_bytes(
    url: str,
    *,
    timeout: float = 60.0,
    headers: dict[str, str] | None = None,
) -> bytes:
    """Download URL bytes, raising FetchRateLimitedError on HTTP 429/503/quota pages."""
    req_headers = {"User-Agent": "CrossCAD-IR-Bench/0.1"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            if status in (429, 503):
                raise FetchRateLimitedError(f"FETCH_RATE_LIMITED: HTTP {status} for {url}")
            content_type = (resp.headers.get("Content-Type") or "").lower()
            data = resp.read()
            if "text/html" in content_type and not url.lower().endswith((".html", ".htm")):
                raise FetchRateLimitedError(
                    f"FETCH_RATE_LIMITED: unexpected Content-Type={content_type} for {url}"
                )
            return data
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 429, 503):
            raise FetchRateLimitedError(f"FETCH_RATE_LIMITED: HTTP {exc.code} for {url}") from exc
        raise FetchError(f"HTTP {exc.code} fetching {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise FetchError(f"Network error fetching {url}: {exc.reason}") from exc


def download_to_file(
    url: str,
    dest_path: Path,
    *,
    expected_kind: ExpectedKind = "any",
    timeout: float = 600.0,
    headers: dict[str, str] | None = None,
    chunk_size: int = 65536,
) -> Path:
    """Stream URL response in chunks to a temporary file and atomically replace dest_path.

    Sniffs the first chunk to reject HTML quota/rate-limit pages immediately without
    buffering multi-gigabyte archives in memory.
    """
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    req_headers = {"User-Agent": "CrossCAD-IR-Bench/0.1"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    fd, tmp_name = tempfile.mkstemp(prefix=".dl_", dir=str(dest.parent))
    tmp_path = Path(tmp_name)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            if status in (429, 503):
                raise FetchRateLimitedError(f"FETCH_RATE_LIMITED: HTTP {status} for {url}")
            content_type = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in content_type and not url.lower().endswith((".html", ".htm")):
                raise FetchRateLimitedError(
                    f"FETCH_RATE_LIMITED: unexpected Content-Type={content_type} for {url}"
                )
            with os.fdopen(fd, "wb") as fh:
                fd = -1
                first_chunk = True
                total = 0
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    if first_chunk:
                        sniff_payload_bytes(chunk, expected_kind, source_label=url)
                        first_chunk = False
                    fh.write(chunk)
                    total += len(chunk)
                if total == 0:
                    raise FetchError(f"Empty payload from {url}")
        os.replace(tmp_path, dest)
        return dest
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 429, 503):
            raise FetchRateLimitedError(f"FETCH_RATE_LIMITED: HTTP {exc.code} for {url}") from exc
        raise FetchError(f"HTTP {exc.code} fetching {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise FetchError(f"Network error fetching {url}: {exc.reason}") from exc
    finally:
        if fd != -1:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
