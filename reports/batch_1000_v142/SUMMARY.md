# CrossCAD-IR-Bench Summary Report

- **Schema**: `crosscad-bench-summary/1`
- **Total raw samples**: `1000` | **Excluded `D_dirty_source_data`**: `39` | **Effective clean denominator**: `961`

## Four-Stage Conversion Funnel

| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |
| --- | ---: | ---: | ---: |
| `S1_transpiled` | 695/1000 | 69.50% | 695/961 (72.32%) |
| `S2_l0_valid` | 695/1000 | 69.50% | 695/961 (72.32%) |
| `S3_l2_compiled` | 695/1000 | 69.50% | 695/961 (72.32%) |
| `S4_l3_reloaded_match` | 577/1000 | 57.70% | 577/961 (60.04%) |

## By Dataset

| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | 500 | 500 | 443 | 88.60% | 88.60% |
| `freecad_library` | 300 | 266 | 0 | 0.00% | 0.00% |
| `fusion360_gallery` | 200 | 195 | 134 | 67.00% | 68.72% |

## Root-Cause Triage Breakdown

| Category | Count | Share (Raw) |
| --- | ---: | ---: |
| `PASS` | 577 | 57.70% |
| `A_protocol_semantic` | 0 | 0.00% |
| `B_transpiler_or_exporter` | 266 | 26.60% |
| `C_adapter_or_kernel` | 118 | 11.80% |
| `D_dirty_source_data` | 39 | 3.90% |
| `INFRA_FETCH_ERROR` | 0 | 0.00% |

## OCCT Neutral Referee Cross-Check

- **Checked items**: `0`
- **Worst `symmetric_max_mm`**: `N/A`

## Node Coverage

| Node Type | Occurrences | In S4-Passed Items |
| --- | ---: | ---: |
| `extrude` | 1750 | 1147 |
| `sketch` | 1750 | 1147 |

## `C_adapter_or_kernel` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `OCCT_COMPOUND_CENTER_OF_MASS_BUG` | `fusion360_gallery` | 61 | `f360_106815_f6580357_0000`, `f360_107055_0500fdd1_0013`, `f360_107055_0500fdd1_0014`, `f360_107260_5d11b1b9_0000`, `f360_107386_7eb12469_0000` |
| `OCCT_COMPOUND_CENTER_OF_MASS_BUG` | `deepcad` | 57 | `dc_0009_00092425`, `dc_0010_00101479`, `dc_0013_00131013`, `dc_0013_00135198`, `dc_0014_00144967` |

## Top `A_protocol_semantic` Candidates (for `RFC-004`)

No `A_protocol_semantic` gaps recorded in this run.
