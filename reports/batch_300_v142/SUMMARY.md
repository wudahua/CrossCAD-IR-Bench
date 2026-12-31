# CrossCAD-IR-Bench Summary Report

- **Schema**: `crosscad-bench-summary/1`
- **Total raw samples**: `300` | **Excluded `D_dirty_source_data`**: `13` | **Effective clean denominator**: `287`

## Four-Stage Conversion Funnel

| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |
| --- | ---: | ---: | ---: |
| `S1_transpiled` | 241/300 | 80.33% | 241/287 (83.97%) |
| `S2_l0_valid` | 241/300 | 80.33% | 241/287 (83.97%) |
| `S3_l2_compiled` | 241/300 | 80.33% | 241/287 (83.97%) |
| `S4_l3_reloaded_match` | 219/300 | 73.00% | 219/287 (76.31%) |

## By Dataset

| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | 150 | 150 | 150 | 100.00% | 100.00% |
| `freecad_library` | 90 | 79 | 14 | 15.56% | 17.72% |
| `fusion360_gallery` | 60 | 58 | 55 | 91.67% | 94.83% |

## Root-Cause Triage Breakdown

| Category | Count | Share (Raw) |
| --- | ---: | ---: |
| `PASS` | 219 | 73.00% |
| `A_protocol_semantic` | 0 | 0.00% |
| `B_transpiler_or_exporter` | 46 | 15.33% |
| `C_adapter_or_kernel` | 22 | 7.33% |
| `D_dirty_source_data` | 13 | 4.33% |
| `INFRA_FETCH_ERROR` | 0 | 0.00% |

## OCCT Neutral Referee Cross-Check

- **Checked items**: `0`
- **Worst `symmetric_max_mm`**: `N/A`

## Node Coverage

| Node Type | Occurrences | In S4-Passed Items |
| --- | ---: | ---: |
| `chamfer` | 4 | 0 |
| `circular_pattern` | 3 | 1 |
| `combine` | 1 | 0 |
| `extrude` | 506 | 481 |
| `linear_pattern` | 1 | 0 |
| `mirror` | 3 | 3 |
| `revolve` | 4 | 0 |
| `sketch` | 510 | 481 |

## `B_transpiler_or_exporter` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `GAP_UNSUPPORTED_FEATURE_TREE` | `freecad_library` | 46 | `fc_001_square_bar_40_en1005`, `fc_002_flat_bar_60x6_en1005`, `fc_003_upe-profile_200_din1`, `fc_004_he-m-profile_340_din`, `fc_005_angle_bar_70x50x6_en` |

## `C_adapter_or_kernel` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `OCCT_OTHER_BUILD_ERROR` | `freecad_library` | 15 | `fc_012_screw_m5x22_iso4762_`, `fc_014_screw_m2x8_iso4762_8`, `fc_015_led_holder`, `fc_016_screw_m5x65_iso4762_`, `fc_019_screw_m5x35_iso4762_` |
| `BASELINE_FAIL` | `freecad_library` | 2 | `fc_028_sprocket_iso606_simp`, `fc_058_sprocket_iso606_simp` |
| `OCCT_WIRE_OR_FACE_FAILED` | `fusion360_gallery` | 2 | `f360_133424_315bcaeb_0001`, `f360_133604_d1452929_0000` |
| `BASELINE_ZERO_VOLUME` | `fusion360_gallery` | 1 | `f360_55216_d28562a7_0000` |
| `OCCT_BOOLEAN_OR_SOLID_FAILED` | `freecad_library` | 1 | `fc_051_iso4762_hex_socket_h` |
| `OCCT_FEATURE_OP_FAILED` | `freecad_library` | 1 | `fc_089_iso4762_hex_socket_h` |

## Unsupported Feature Tree Types (`FreeCAD-library`)

| FreeCAD `TypeId` | Records Mentioning | Share of Flagged |
| --- | ---: | ---: |
| `Part::Extrusion:non_positive_length` | 44 | 95.65% |
| `Part::FeaturePython` | 1 | 2.17% |
| `dead_brep:Part::Feature` | 1 | 2.17% |

## Top `A_protocol_semantic` Candidates (for `RFC-004`)

No `A_protocol_semantic` gaps recorded in this run.
