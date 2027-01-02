# CrossCAD-IR-Bench Summary Report

- **Schema**: `crosscad-bench-summary/1`
- **Total raw samples**: `20` | **Excluded `D_dirty_source_data`**: `0` | **Effective clean denominator**: `20`

## Four-Stage Conversion Funnel

| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |
| --- | ---: | ---: | ---: |
| `S1_transpiled` | 20/20 | 100.00% | 20/20 (100.00%) |
| `S2_l0_valid` | 20/20 | 100.00% | 20/20 (100.00%) |
| `S3_l2_compiled` | 20/20 | 100.00% | 20/20 (100.00%) |
| `S4_l3_reloaded_match` | 20/20 | 100.00% | 20/20 (100.00%) |

## By Dataset

| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| `synthetic_mit` | 20 | 20 | 20 | 100.00% | 100.00% |

## Root-Cause Triage Breakdown

| Category | Count | Share (Raw) |
| --- | ---: | ---: |
| `PASS` | 20 | 100.00% |
| `A_protocol_semantic` | 0 | 0.00% |
| `B_transpiler_or_exporter` | 0 | 0.00% |
| `C_adapter_or_kernel` | 0 | 0.00% |
| `D_dirty_source_data` | 0 | 0.00% |
| `INFRA_FETCH_ERROR` | 0 | 0.00% |

## OCCT Neutral Referee Cross-Check

- **Checked items**: `20`
- **Worst `symmetric_max_mm`**: `< 0.01 mm`

## Node Coverage

| Node Type | Occurrences | In S4-Passed Items |
| --- | ---: | ---: |
| `box` | 5 | 5 |
| `chamfer` | 1 | 1 |
| `combine` | 1 | 1 |
| `extrude` | 16 | 16 |
| `fillet` | 1 | 1 |
| `hole` | 1 | 1 |
| `revolve` | 1 | 1 |
| `shell` | 1 | 1 |
| `sketch` | 19 | 19 |
| `surface_offset` | 1 | 1 |
| `surface_planar` | 2 | 2 |
| `thicken` | 1 | 1 |

## Sketch Design Intent Coverage (2.0)

| Dataset | `source_intent_available` | Models w/ Intent | Sketches (FD) | Constraints (Src→Exp→Ret / RB) | Dimensions (Src→Exp→Ret / RB) | Drop Ext | Drop Unsup | Silent Unexp | Undecl Field |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `synthetic_mit` | `false` | 0 | 19 (0) | 0→0→0 / 0 | 0→0→0 / 0 | 0 | 0 | 0 | 0 |

## `B_transpiler_or_exporter` Failure Sub-Reason Breakdown

No `B_transpiler_or_exporter` failures recorded in this run.

## `C_adapter_or_kernel` Failure Sub-Reason Breakdown

No `C_adapter_or_kernel` failures recorded in this run.

## Top `A_protocol_semantic` Candidates (for `RFC-004`)

No `A_protocol_semantic` gaps recorded in this run.
