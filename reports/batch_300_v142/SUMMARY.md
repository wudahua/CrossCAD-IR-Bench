# CrossCAD-IR-Bench Summary Report

- **Schema**: `crosscad-bench-summary/1`
- **Total raw samples**: `300` | **Excluded `D_dirty_source_data`**: `13` | **Effective clean denominator**: `287`

## Four-Stage Conversion Funnel

| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |
| --- | ---: | ---: | ---: |
| `S1_transpiled` | 208/300 | 69.33% | 208/287 (72.47%) |
| `S2_l0_valid` | 208/300 | 69.33% | 208/287 (72.47%) |
| `S3_l2_compiled` | 208/300 | 69.33% | 208/287 (72.47%) |
| `S4_l3_reloaded_match` | 172/300 | 57.33% | 172/287 (59.93%) |

## By Dataset

| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | 150 | 150 | 134 | 89.33% | 89.33% |
| `freecad_library` | 90 | 79 | 0 | 0.00% | 0.00% |
| `fusion360_gallery` | 60 | 58 | 38 | 63.33% | 65.52% |

## Root-Cause Triage Breakdown

| Category | Count | Share (Raw) |
| --- | ---: | ---: |
| `PASS` | 172 | 57.33% |
| `A_protocol_semantic` | 0 | 0.00% |
| `B_transpiler_or_exporter` | 79 | 26.33% |
| `C_adapter_or_kernel` | 36 | 12.00% |
| `D_dirty_source_data` | 13 | 4.33% |
| `INFRA_FETCH_ERROR` | 0 | 0.00% |

## OCCT Neutral Referee Cross-Check

- **Checked items**: `0`
- **Worst `symmetric_max_mm`**: `N/A`

## Node Coverage

| Node Type | Occurrences | In S4-Passed Items |
| --- | ---: | ---: |
| `extrude` | 467 | 319 |
| `sketch` | 467 | 319 |

## `C_adapter_or_kernel` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `OCCT_OTHER_BUILD_ERROR` | `fusion360_gallery` | 17 | `f360_106815_f6580357_0000`, `f360_107055_0500fdd1_0014`, `f360_121027_9ae27724_0000`, `f360_121174_1345e289_0000`, `f360_121264_68fcc38a_0000` |
| `OCCT_OTHER_BUILD_ERROR` | `deepcad` | 16 | `dc_0014_00144967`, `dc_0015_00152462`, `dc_0025_00256514`, `dc_0029_00293822`, `dc_0030_00304331` |
| `OCCT_WIRE_OR_FACE_FAILED` | `fusion360_gallery` | 2 | `f360_133424_315bcaeb_0001`, `f360_133604_d1452929_0000` |
| `BASELINE_NEGATIVE_VOLUME` | `fusion360_gallery` | 1 | `f360_55216_d28562a7_0000` |

## Top `A_protocol_semantic` Candidates (for `RFC-004`)

No `A_protocol_semantic` gaps recorded in this run.
