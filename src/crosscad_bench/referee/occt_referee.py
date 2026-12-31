"""Pure-Python host wrapper for the neutral headless OCCT geometric referee."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path
from typing import Any

_WORKER_PATH = Path(__file__).resolve().with_name("_occt_worker.py")


def resolve_freecadcmd(explicit: list[str] | None = None) -> list[str]:
    """Locate headless FreeCADCmd binary without mutating global PATH."""
    if explicit:
        return list(explicit)
    env_cmd = os.environ.get("FREECAD_TEST_COMMAND")
    if env_cmd:
        stripped = env_cmd.strip()
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            if isinstance(parsed, list) and parsed:
                return [str(x) for x in parsed]
        return [stripped]
    for name in ("freecadcmd", "FreeCADCmd", "freecadcmd.exe", "FreeCADCmd.exe"):
        found = shutil.which(name)
        if found:
            return [found]
    if os.name == "nt":
        for root in (Path("D:/Program Files"), Path("C:/Program Files")):
            if not root.is_dir():
                continue
            for pat in ("FreeCAD*/bin/freecadcmd.exe", "FreeCAD*/bin/FreeCADCmd.exe"):
                for cand in sorted(root.glob(pat), reverse=True):
                    if cand.is_file():
                        return [str(cand)]
    raise RuntimeError(
        "No FreeCADCmd executable found; install FreeCAD or set FREECAD_TEST_COMMAND."
    )


def run_occt_referee(
    ref_path: Path,
    test_path: Path,
    *,
    samples: int = 1024,
    seam_check: bool = False,
    seam_stations: int = 16,
    seed: int = 20261231,
    timeout: float = 60.0,
    freecadcmd: list[str] | None = None,
) -> dict[str, Any]:
    """Compare two STEP/BREP/FCStd files via isolated headless OCCT subprocess."""
    ref_p = Path(ref_path).resolve()
    test_p = Path(test_path).resolve()
    if not ref_p.is_file():
        return {"ok": False, "error": f"Reference file not found: {ref_p}"}
    if not test_p.is_file():
        return {"ok": False, "error": f"Target file not found: {test_p}"}

    try:
        cmd = resolve_freecadcmd(freecadcmd)
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc)}

    with tempfile.TemporaryDirectory(prefix="occt_ref_") as td:
        job_path = Path(td) / "job.json"
        out_path = Path(td) / "report.json"
        job = {
            "ref": str(ref_p),
            "test": str(test_p),
            "samples": int(samples),
            "seed": int(seed),
            "seam_check": bool(seam_check),
            "seam_stations": int(seam_stations),
            "out": str(out_path),
        }
        job_path.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        snippet = (
            "import runpy; "
            f"ns = runpy.run_path({str(_WORKER_PATH)!r}); "
            f"ns['run_job']({str(job_path)!r})"
        )
        try:
            proc = subprocess.run(
                [*cmd, "-c", snippet],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "timed_out": True,
                "error": f"occt-referee timed out after {timeout:g}s",
            }
        except OSError as exc:
            return {"ok": False, "error": f"Failed to start FreeCADCmd: {exc}"}

        if proc.returncode != 0 or not out_path.is_file():
            payload: dict[str, Any] = {
                "ok": False,
                "returncode": proc.returncode,
                "error": (proc.stderr or proc.stdout or f"worker exit {proc.returncode}").strip()[:1000],
            }
            if proc.returncode < 0:
                sig = -proc.returncode
                try:
                    sig_name = signal.Signals(sig).name
                except ValueError:
                    sig_name = str(sig)
                payload["crashed"] = True
                payload["signal"] = sig_name
            elif proc.returncode == 139:
                payload["crashed"] = True
                payload["signal"] = "SIGSEGV"
            return payload

        return json.loads(out_path.read_text(encoding="utf-8"))


def run_occt_referee_batch(
    pairs: list[tuple[Path, Path]],
    **kwargs: Any,
) -> list[dict[str, Any]]:
    """Run headless OCCT referee across a batch of `(ref, test)` file pairs."""
    results = []
    for ref_p, test_p in pairs:
        res = run_occt_referee(ref_p, test_p, **kwargs)
        res["ref"] = Path(ref_p).name
        res["test"] = Path(test_p).name
        results.append(res)
    return results
