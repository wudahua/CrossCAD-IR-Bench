# CrossCAD-IR-Bench Summary Report

- **Schema**: `crosscad-bench-summary/1`
- **Total raw samples**: `300` | **Excluded `D_dirty_source_data`**: `11` | **Effective clean denominator**: `289`

## Four-Stage Conversion Funnel

| Stage | Passed | Raw Pass Rate | Clean Pass Rate (excl. `D_dirty_source_data`) |
| --- | ---: | ---: | ---: |
| `S1_transpiled` | 160/300 | 53.33% | 160/289 (55.36%) |
| `S2_l0_valid` | 160/300 | 53.33% | 160/289 (55.36%) |
| `S3_l2_compiled` | 160/300 | 53.33% | 160/289 (55.36%) |
| `S4_l3_reloaded_match` | 144/300 | 48.00% | 144/289 (49.83%) |

## By Dataset

| Dataset | Raw | Clean | S4 Passed | Raw Rate | Clean Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| `deepcad` | 150 | 150 | 112 | 74.67% | 74.67% |
| `freecad_library` | 90 | 79 | 0 | 0.00% | 0.00% |
| `fusion360_gallery` | 60 | 60 | 32 | 53.33% | 53.33% |

## Root-Cause Triage Breakdown

| Category | Count | Share (Raw) |
| --- | ---: | ---: |
| `PASS` | 144 | 48.00% |
| `A_protocol_semantic` | 50 | 16.67% |
| `B_transpiler_or_exporter` | 79 | 26.33% |
| `C_adapter_or_kernel` | 16 | 5.33% |
| `D_dirty_source_data` | 11 | 3.67% |
| `INFRA_FETCH_ERROR` | 0 | 0.00% |

## OCCT Neutral Referee Cross-Check

- **Checked items**: `0`
- **Worst `symmetric_max_mm`**: `N/A`

## Node Coverage

| Node Type | Occurrences | In S4-Passed Items |
| --- | ---: | ---: |
| `extrude` | 222 | 185 |
| `sketch` | 222 | 185 |

## Top `A_protocol_semantic` Candidates (for `RFC-004`)

| Error Code | Dataset | Count | Sample Item IDs |
| --- | --- | ---: | --- |
| `multi_region_subloop` | `deepcad` | 34 | `dc_0002_00024399`, `dc_0006_00067561`, `dc_0008_00081523`, `dc_0015_00153050`, `dc_0019_00199650` |
| `multi_region_subloop` | `fusion360_gallery` | 16 | `f360_120800_6ee246cf_0001`, `f360_120872_5a39c4ca_0000`, `f360_120963_e17cdfa1_0000`, `f360_121027_9ae27724_0000`, `f360_121174_1345e289_0000` |
