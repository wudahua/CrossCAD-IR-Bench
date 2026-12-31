# CrossCAD-IR-Bench

[![ci-smoke](https://github.com/wudahua/CrossCAD-IR-Bench/actions/workflows/ci-smoke.yml/badge.svg)](https://github.com/wudahua/CrossCAD-IR-Bench/actions/workflows/ci-smoke.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![CrossCAD-IR Baseline](https://img.shields.io/badge/CrossCAD--IR-v1.4.2-blue.svg)](https://github.com/wudahua/CrossCAD-IR/releases/tag/v1.4.2)

Headless **300–1,000 model stress-testing harness** and **neutral OCCT geometric referee** for the [`CrossCAD-IR`](https://github.com/wudahua/CrossCAD-IR) cross-CAD interoperability ecosystem (MIT).

## Ecosystem Role

| Layer | Repository | Responsibility |
| --- | --- | --- |
| Protocol & Governance Hub | [`wudahua/CrossCAD-IR`](https://github.com/wudahua/CrossCAD-IR) (MIT) | Layer 1 contract, frozen profiles `1.0–1.4`, offline validator, `L0–L4` matrix |
| 4-Kernel Execution Compilers | `MCP_Solidworks_Mechdog` / `MCP_CREO_MechDog` / `MCP_CATIA_MechDog` / `MCP_FreeCAD_MechDog` | Native parametric modeling, bidirectional translation & `L0–L4` replay |
| **Benchmark & Neutral Referee** | **`wudahua/CrossCAD-IR-Bench`** (MIT, this repo) | Phase 7 long-tail coverage benchmark + Phase 6.5 headless **OCCT** geometric referee |

## Three Governance Red Lines

1. **Zero external models in Git**: External datasets (`DeepCAD`, `FreeCAD-library`, `Fusion 360 Gallery` CC BY-NC 4.0) are never committed. They are downloaded at runtime to `.cache/datasets/` (git-ignored) and verified by SHA-256. See [DATASET_LICENSES.md](DATASET_LICENSES.md).
2. **MIT Clean-Room isolation**: Confirmed `A_protocol_semantic` gaps must be distilled into fresh, independently dimensioned MIT synthetic reproducers before reporting to `wudahua/CrossCAD-IR`.
3. **Zero AGPL-3.0 migration**: Built strictly on MIT packages (`crosscad-ir@v1.4.2`, `MCP_FreeCAD_MechDog`).

## Quick Start

```bash
uv sync --python 3.12 --extra freecad --extra dev

# Optional: point to FreeCADCmd executable as a JSON argv array
# PowerShell: $env:FREECAD_TEST_COMMAND = '["D:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe"]'
# Bash:       export FREECAD_TEST_COMMAND='["/usr/bin/freecadcmd"]'

# Run full unit tests + 20 synthetic MIT smoke fixtures
uv run pytest -q

# Run 20-fixture headless pipeline + OCCT referee + deterministic report
uv run crosscad-bench run-headless \
  --manifest manifests/smoke_20_synthetic_mit.json \
  --out /tmp/smoke_20.jsonl \
  --with-referee

uv run crosscad-bench report \
  --input /tmp/smoke_20.jsonl \
  --out-md reports/latest_smoke_20.md
```

## CLI Subcommands

- `crosscad-bench fetch` — Fetch manifest items into `.cache/datasets/` with SHA-256 & header checks (`FETCH_RATE_LIMITED` guard).
- `crosscad-bench transpile` — Convert DeepCAD / Fusion 360 Gallery JSON (or probe `.FCStd` roundtrip) to `crosscad-ir/1.4`.
- `crosscad-bench run-headless` — Execute isolated 4-stage pipeline (`S1` transpile → `S2` L0 → `S3` L2 → `S4` headless FreeCAD L3 + `final_reload`).
- `crosscad-bench occt-referee` — Compare two STEP/BREP/FCStd shapes via headless OCCT (`BRepExtrema_DistShapeShape` bidirectional P95/max + optional G0/G1/G2 seam sampling).
- `crosscad-bench triage` — Apply 4-bucket root-cause classifier (`A_protocol_semantic` / `B_transpiler_or_exporter` / `C_adapter_or_kernel` / `D_dirty_source_data`).
- `crosscad-bench report` — Generate deterministic, zero-clock-drift `SUMMARY.md`, `summary.json`, `node_coverage.json`, and `triage_A_candidates.json`.

## Latest Results

- **20-fixture MIT smoke (`v0.4.0`)**: [reports/latest_smoke_20.md](reports/latest_smoke_20.md) — `20/20` passed across `S1`–`S4` + OCCT referee `< 0.01 mm`.
- **1,000-model stratified batch (`seed=20261231`)**: [reports/batch_1000_v142/SUMMARY.md](reports/batch_1000_v142/SUMMARY.md) — `1,000/1,000` completed in `12m59s` across 4 shards (zero crashes, `0 INFRA_FETCH_ERROR`), `577/1,000` raw (`577/961 = 60.04%` clean) S4 pass:
  - `deepcad` (500): **`443/500` (`88.60%`)** S4 pass; `57` hit `OCCT_COMPOUND_CENTER_OF_MASS_BUG`
  - `fusion360_gallery` (200, CC-BY-NC-4.0): **`134/200` (`67.00%` raw / `68.72%` clean)** S4 pass; `61` hit `OCCT_COMPOUND_CENTER_OF_MASS_BUG`; `5` `D_dirty_source_data`
  - `freecad_library` (300 @ `398e284626`): `0/266` clean (`34 D_dirty_source_data`; `266 B_transpiler_or_exporter` — `exporter.py` requires `crosscad_parametric_mode` tag)
  - **`118/118` (`100%`) of `C_adapter_or_kernel` failures** trace to one line in `MCP_FreeCAD_MechDog v0.4.0`: `_freecad_worker.py:1470` (`AttributeError: 'Part.Compound' object has no attribute 'CenterOfMass'`)!
- **300-model `M3-2` multi-face fix before/after**: [reports/batch_300_v142/SUMMARY.md](reports/batch_300_v142/SUMMARY.md) — eliminating `multi_region_subloop` false positive drove `A_protocol_semantic` **`50 → 0`** and S4 pass **`144/300 → 172/300` (`+28`; `DeepCAD 74.67% → 89.33%`, `Fusion 53.33% → 63.33%`)**.
- **`S12` 3-kernel OCCT referee**: [reports/s12_occt_referee_v142.md](reports/s12_occt_referee_v142.md) — CATIA CGM vs SW Parasolid vs FreeCAD OCCT (`no_window` & `circular_window` agree to sub-0.02 mm³; 6-point periodic cubic spline diverges `16,855.92 < 16,868.18 < 16,873.11 mm³`).

## Milestones

- **M1 (Done)**: Repository scaffold, governance, 3-tier fetchers, transpilers, isolated L3 runner, OCCT referee, triage/report engine, 20 MIT synthetic smoke fixtures, and CI workflows.
- **M2 (Done)**: 300-model stratified manifest (`DeepCAD 150` / `FreeCAD-library 90` / `Fusion 60`), 4-shard baseline report, streaming archive hardening, and `S12` visor 3-kernel OCCT attribution.
- **M3 (Done)**: Upgraded to `MCP_FreeCAD_MechDog v0.4.0`, eliminated `multi_region_subloop` false positives, added `C_adapter_or_kernel` sub-reason breakdown, and completed `1,000/1,000` 4-shard headless stress run.
- **M4**: Distill true `A_protocol_semantic` gaps (e.g., periodic cubic spline parameterization, asymmetric two-side extrude) into clean-room MIT reproducers to feed `CrossCAD-IR` `RFC-004`.
