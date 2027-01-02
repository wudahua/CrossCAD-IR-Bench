# CrossCAD-IR-Bench Summary Report

- **Schema**: `crosscad-bench-summary/1`
- **Total raw samples**: `1000` | **Excluded `D_dirty_source_data`**: `38` | **Effective clean denominator**: `962`

## Four-Stage Conversion Funnel

| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |
| --- | ---: | ---: | ---: |
| `S1_transpiled` | 958/1000 | 95.80% | 958/962 (99.58%) |
| `S2_l0_valid` | 958/1000 | 95.80% | 958/962 (99.58%) |
| `S3_l2_compiled` | 958/1000 | 95.80% | 958/962 (99.58%) |
| `S4_l3_reloaded_match` | 930/1000 | 93.00% | 930/962 (96.67%) |

## By Dataset

| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | 500 | 500 | 500 | 100.00% | 100.00% |
| `freecad_library` | 300 | 267 | 237 | 79.00% | 88.76% |
| `fusion360_gallery` | 200 | 195 | 193 | 96.50% | 98.97% |

## Root-Cause Triage Breakdown

| Category | Count | Share (Raw) |
| --- | ---: | ---: |
| `PASS` | 930 | 93.00% |
| `A_protocol_semantic` | 0 | 0.00% |
| `B_transpiler_or_exporter` | 4 | 0.40% |
| `C_adapter_or_kernel` | 28 | 2.80% |
| `D_dirty_source_data` | 38 | 3.80% |
| `INFRA_FETCH_ERROR` | 0 | 0.00% |

## OCCT Neutral Referee Cross-Check

- **Checked items**: `0`
- **Worst `symmetric_max_mm`**: `N/A`

## Node Coverage

| Node Type | Occurrences | In S4-Passed Items |
| --- | ---: | ---: |
| `chamfer` | 20 | 10 |
| `circular_pattern` | 11 | 1 |
| `combine` | 16 | 7 |
| `extrude` | 2058 | 1990 |
| `fillet` | 8 | 8 |
| `hole` | 1 | 0 |
| `linear_pattern` | 2 | 0 |
| `loft` | 2 | 0 |
| `mirror` | 3 | 3 |
| `mirror_body` | 1 | 1 |
| `revolve` | 84 | 60 |
| `sketch` | 2150 | 2050 |
| `sweep` | 2 | 0 |

## Sketch Design Intent Coverage (2.0)

| Dataset | `source_intent_available` | Models w/ Intent | Sketches (FD) | Constraints (Src→Exp→Ret / RB) | Dimensions (Src→Exp→Ret / RB) | Drop Ext | Drop Unsup | Silent Unexp | Undecl Field |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | `false` | 0 | 1043 (0) | 0→0→0 / 0 | 0→0→0 / 0 | 0 | 0 | 0 | 0 |
| `freecad_library` | `true` | 223 | 400 (138) | 6300→5855→5571 / 6 | 1585→1576→1548 / 0 | 454 | 441 | 0 | 2 |
| `fusion360_gallery` | `false` | 0 | 707 (0) | 0→0→0 / 0 | 0→0→0 / 0 | 0 | 0 | 0 | 0 |

## `B_transpiler_or_exporter` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `EXPORT_UNDECLARED_VENDOR_FIELD` | `freecad_library` | 2 | `fc_219_din127_class_b_m24gr`, `fc_225_screw_tornillo_screw` |
| `GAP_UNSUPPORTED_FEATURE_TREE` | `freecad_library` | 2 | `fc_054_led_holder_plug`, `fc_186_gt2pulley` |

## `C_adapter_or_kernel` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `BASELINE_FAIL` | `freecad_library` | 23 | `fc_015_led_holder`, `fc_016_screw_m5x65_iso4762_`, `fc_028_sprocket_iso606_simp`, `fc_045_screw_m5x150_iso4762`, `fc_056_sprocket_iso606_simp` |
| `OCCT_DEGENERATE_CURVE` | `freecad_library` | 2 | `fc_085_profile_bosh_30x30mm`, `fc_094_sk08` |
| `OCCT_OTHER_BUILD_ERROR` | `fusion360_gallery` | 2 | `f360_107573_b6e2ab64_0001`, `f360_133564_b5340c41_0004` |
| `OCCT_OTHER_BUILD_ERROR` | `freecad_library` | 1 | `fc_241_sprocket_iso606_simp` |

## Unsupported Feature Tree Types (`FreeCAD-library`)

| FreeCAD `TypeId` | Records Mentioning | Share of Flagged |
| --- | ---: | ---: |
| `Part::FeaturePython` | 2 | 100.00% |

## Top `A_protocol_semantic` Candidates (for `RFC-004`)

No `A_protocol_semantic` gaps recorded in this run.
