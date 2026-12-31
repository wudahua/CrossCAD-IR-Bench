# CrossCAD-IR-Bench Summary Report

- **Schema**: `crosscad-bench-summary/1`
- **Total raw samples**: `300` | **Excluded `D_dirty_source_data`**: `13` | **Effective clean denominator**: `287`

## Four-Stage Conversion Funnel

| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |
| --- | ---: | ---: | ---: |
| `S1_transpiled` | 222/300 | 74.00% | 222/287 (77.35%) |
| `S2_l0_valid` | 222/300 | 74.00% | 222/287 (77.35%) |
| `S3_l2_compiled` | 222/300 | 74.00% | 222/287 (77.35%) |
| `S4_l3_reloaded_match` | 215/300 | 71.67% | 215/287 (74.91%) |

## By Dataset

| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | 150 | 150 | 150 | 100.00% | 100.00% |
| `freecad_library` | 90 | 79 | 10 | 11.11% | 12.66% |
| `fusion360_gallery` | 60 | 58 | 55 | 91.67% | 94.83% |

## Root-Cause Triage Breakdown

| Category | Count | Share (Raw) |
| --- | ---: | ---: |
| `PASS` | 215 | 71.67% |
| `A_protocol_semantic` | 0 | 0.00% |
| `B_transpiler_or_exporter` | 65 | 21.67% |
| `C_adapter_or_kernel` | 7 | 2.33% |
| `D_dirty_source_data` | 13 | 4.33% |
| `INFRA_FETCH_ERROR` | 0 | 0.00% |

## OCCT Neutral Referee Cross-Check

- **Checked items**: `0`
- **Worst `symmetric_max_mm`**: `N/A`

## Node Coverage

| Node Type | Occurrences | In S4-Passed Items |
| --- | ---: | ---: |
| `circular_pattern` | 2 | 0 |
| `extrude` | 485 | 474 |
| `revolve` | 2 | 0 |
| `sketch` | 487 | 474 |

## `C_adapter_or_kernel` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `BASELINE_FAIL` | `freecad_library` | 4 | `fc_028_sprocket_iso606_simp`, `fc_058_sprocket_iso606_simp`, `fc_069_gantry_plate_20mm_v_`, `fc_088_profile_bosh_30x30mm` |
| `OCCT_WIRE_OR_FACE_FAILED` | `fusion360_gallery` | 2 | `f360_133424_315bcaeb_0001`, `f360_133604_d1452929_0000` |
| `BASELINE_ZERO_VOLUME` | `fusion360_gallery` | 1 | `f360_55216_d28562a7_0000` |

## Unsupported Feature Tree Types (`FreeCAD-library`)

| FreeCAD `TypeId` | Records Mentioning | Share of Flagged |
| --- | ---: | ---: |
| `PartDesign::Pocket` | 16 | 76.19% |
| `Part::Feature` | 1 | 4.76% |
| `Part::FeaturePython` | 1 | 4.76% |
| `PartDesign::Chamfer` | 1 | 4.76% |
| `PartDesign::LinearPattern` | 1 | 4.76% |
| `PartDesign::Mirrored:missing_originals` | 1 | 4.76% |
| `PartDesign::MultiTransform` | 1 | 4.76% |
| `PartDesign::Pad` | 1 | 4.76% |
| `PartDesign::PolarPattern:missing_original` | 1 | 4.76% |
| `PartDesign::Revolution` | 1 | 4.76% |

## Top `A_protocol_semantic` Candidates (for `RFC-004`)

No `A_protocol_semantic` gaps recorded in this run.
