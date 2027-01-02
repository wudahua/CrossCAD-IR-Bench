# CrossCAD-IR-Bench Summary Report

- **Schema**: `crosscad-bench-summary/1`
- **Total raw samples**: `300` | **Excluded `D_dirty_source_data`**: `13` | **Effective clean denominator**: `287`

## Four-Stage Conversion Funnel

| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |
| --- | ---: | ---: | ---: |
| `S1_transpiled` | 285/300 | 95.00% | 285/287 (99.30%) |
| `S2_l0_valid` | 285/300 | 95.00% | 285/287 (99.30%) |
| `S3_l2_compiled` | 285/300 | 95.00% | 285/287 (99.30%) |
| `S4_l3_reloaded_match` | 277/300 | 92.33% | 277/287 (96.52%) |

## By Dataset

| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | 150 | 150 | 150 | 100.00% | 100.00% |
| `freecad_library` | 90 | 79 | 72 | 80.00% | 91.14% |
| `fusion360_gallery` | 60 | 58 | 55 | 91.67% | 94.83% |

## Root-Cause Triage Breakdown

| Category | Count | Share (Raw) |
| --- | ---: | ---: |
| `PASS` | 277 | 92.33% |
| `A_protocol_semantic` | 0 | 0.00% |
| `B_transpiler_or_exporter` | 2 | 0.67% |
| `C_adapter_or_kernel` | 8 | 2.67% |
| `D_dirty_source_data` | 13 | 4.33% |
| `INFRA_FETCH_ERROR` | 0 | 0.00% |

## OCCT Neutral Referee Cross-Check

- **Checked items**: `0`
- **Worst `symmetric_max_mm`**: `N/A`

## Node Coverage

| Node Type | Occurrences | In S4-Passed Items |
| --- | ---: | ---: |
| `chamfer` | 4 | 4 |
| `circular_pattern` | 3 | 1 |
| `combine` | 6 | 2 |
| `extrude` | 552 | 539 |
| `linear_pattern` | 2 | 0 |
| `loft` | 2 | 0 |
| `mirror` | 3 | 3 |
| `revolve` | 21 | 16 |
| `sketch` | 581 | 555 |
| `sweep` | 2 | 0 |

## Sketch Design Intent Coverage (2.0)

| Dataset | `source_intent_available` | Models w/ Intent | Sketches (FD) | Constraints (Src→Exp→Ret / RB) | Dimensions (Src→Exp→Ret / RB) | Drop Ext | Drop Unsup | Silent Unexp | Undecl Field |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | `false` | 0 | 302 (0) | 0→0→0 / 0 | 0→0→0 / 0 | 0 | 0 | 0 | 0 |
| `freecad_library` | `true` | 67 | 114 (36) | 1988→1838→1835 / 3 | 517→514→513 / 1 | 153 | 147 | 0 | 0 |
| `fusion360_gallery` | `false` | 0 | 165 (0) | 0→0→0 / 0 | 0→0→0 / 0 | 0 | 0 | 0 | 0 |

## `B_transpiler_or_exporter` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `GAP_UNSUPPORTED_FEATURE_TREE` | `freecad_library` | 2 | `fc_043_t-slot_20x20_90_join`, `fc_056_led_holder_plug` |

## `C_adapter_or_kernel` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `BASELINE_FAIL` | `freecad_library` | 5 | `fc_015_led_holder`, `fc_016_screw_m5x65_iso4762_`, `fc_028_sprocket_iso606_simp`, `fc_047_screw_m5x150_iso4762`, `fc_058_sprocket_iso606_simp` |
| `OCCT_WIRE_OR_FACE_FAILED` | `fusion360_gallery` | 2 | `f360_133424_315bcaeb_0001`, `f360_133604_d1452929_0000` |
| `BASELINE_ZERO_VOLUME` | `fusion360_gallery` | 1 | `f360_55216_d28562a7_0000` |

## Unsupported Feature Tree Types (`FreeCAD-library`)

| FreeCAD `TypeId` | Records Mentioning | Share of Flagged |
| --- | ---: | ---: |
| `Part::FeaturePython` | 1 | 50.00% |
| `dead_brep:Part::Feature` | 1 | 50.00% |

## Top `A_protocol_semantic` Candidates (for `RFC-004`)

No `A_protocol_semantic` gaps recorded in this run.
