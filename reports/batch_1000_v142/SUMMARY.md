# CrossCAD-IR-Bench Summary Report

- **Schema**: `crosscad-bench-summary/1`
- **Total raw samples**: `1000` | **Excluded `D_dirty_source_data`**: `39` | **Effective clean denominator**: `961`

## Four-Stage Conversion Funnel

| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |
| --- | ---: | ---: | ---: |
| `S1_transpiled` | 749/1000 | 74.90% | 749/961 (77.94%) |
| `S2_l0_valid` | 749/1000 | 74.90% | 749/961 (77.94%) |
| `S3_l2_compiled` | 749/1000 | 74.90% | 749/961 (77.94%) |
| `S4_l3_reloaded_match` | 733/1000 | 73.30% | 733/961 (76.27%) |

## By Dataset

| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | 500 | 500 | 500 | 100.00% | 100.00% |
| `freecad_library` | 300 | 266 | 40 | 13.33% | 15.04% |
| `fusion360_gallery` | 200 | 195 | 193 | 96.50% | 98.97% |

## Root-Cause Triage Breakdown

| Category | Count | Share (Raw) |
| --- | ---: | ---: |
| `PASS` | 733 | 73.30% |
| `A_protocol_semantic` | 0 | 0.00% |
| `B_transpiler_or_exporter` | 212 | 21.20% |
| `C_adapter_or_kernel` | 16 | 1.60% |
| `D_dirty_source_data` | 39 | 3.90% |
| `INFRA_FETCH_ERROR` | 0 | 0.00% |

## OCCT Neutral Referee Cross-Check

- **Checked items**: `0`
- **Worst `symmetric_max_mm`**: `N/A`

## Node Coverage

| Node Type | Occurrences | In S4-Passed Items |
| --- | ---: | ---: |
| `chamfer` | 1 | 0 |
| `circular_pattern` | 9 | 0 |
| `extrude` | 1822 | 1786 |
| `fillet` | 1 | 0 |
| `hole` | 1 | 0 |
| `revolve` | 9 | 0 |
| `sketch` | 1831 | 1786 |

## `C_adapter_or_kernel` Failure Sub-Reason Breakdown

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `BASELINE_FAIL` | `freecad_library` | 14 | `fc_028_sprocket_iso606_simp`, `fc_056_sprocket_iso606_simp`, `fc_068_gantry_plate_20mm_v_`, `fc_085_profile_bosh_30x30mm`, `fc_142_t_type_square_nut` |
| `OCCT_OTHER_BUILD_ERROR` | `fusion360_gallery` | 2 | `f360_107573_b6e2ab64_0001`, `f360_133564_b5340c41_0004` |

## Unsupported Feature Tree Types (`FreeCAD-library`)

| FreeCAD `TypeId` | Records Mentioning | Share of Flagged |
| --- | ---: | ---: |
| `PartDesign::Pocket` | 66 | 72.53% |
| `PartDesign::Pad` | 15 | 16.48% |
| `PartDesign::Revolution` | 5 | 5.49% |
| `PartDesign::Chamfer` | 4 | 4.40% |
| `PartDesign::Fillet` | 4 | 4.40% |
| `Part::Feature` | 2 | 2.20% |
| `Part::FeaturePython` | 2 | 2.20% |
| `Part::Compound` | 1 | 1.10% |
| `Part::Sweep` | 1 | 1.10% |
| `PartDesign::LinearPattern` | 1 | 1.10% |
| `PartDesign::Mirrored:missing_originals` | 1 | 1.10% |
| `PartDesign::MultiTransform` | 1 | 1.10% |
| `PartDesign::Pocket:UpToFace` | 1 | 1.10% |
| `PartDesign::Pocket:UpToFirst` | 1 | 1.10% |
| `PartDesign::PolarPattern:missing_original` | 1 | 1.10% |
| `empty_sketch:Sketch` | 1 | 1.10% |

## Top `A_protocol_semantic` Candidates (for `RFC-004`)

No `A_protocol_semantic` gaps recorded in this run.
