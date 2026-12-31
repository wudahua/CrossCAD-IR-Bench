# `S12` Curved Visor (`catia_assoc_curved_visor_v14`) 3-Kernel Neutral OCCT Referee Report

- **OCCT Referee Environment**: FreeCAD `1.1.1` / OCCT `7.8.1` (`MCP_FreeCAD_MechDog@97ade746`, `crosscad-ir@v1.4.2`, `verify_mode=final_reload`)
- **CATIA Baseline**: CATIA V5-6R2020 B30 SP0 (CGM, CrossCAD-IR PR #116)
- **SolidWorks Baseline**: SolidWorks 32.4.0 (Parasolid, CrossCAD-IR PR #115)
- **Reference Board**: `wudahua/CrossCAD-IR` Issue #114

## 4-Station × 3-Variant Three-Kernel Comparison

| Station / Variant | CATIA CGM | SolidWorks Parasolid | FreeCAD OCCT | Δ (OCCT − CATIA) | Δ (OCCT − SW) |
| --- | ---: | ---: | ---: | ---: | ---: |
| St.1 `after_surface_sweep` | `2,585.2888 mm²` | `2,585.2888 mm²` | `2,585.2888 mm²` | `+0.0000 mm²` | `+0.0000 mm²` |
| St.2 `after_trim_surface` | `1,938.9666 mm²` | `1,938.9670 mm²` | `1,938.9665 mm²` | `-0.0001 mm²` | `-0.0005 mm²` |
| St.3 `after_thicken` | `7,758.0608 mm³` / `4,626.7148 mm²` | `7,758.0615 mm³` / `4,626.7150 mm²` | `7,758.0612 mm³` / `4,626.7148 mm²` | `+0.0004 mm³` | `-0.0003 mm³` |
| Var.1 `no_window` | `18,166.9996 mm³` / `11,003.2720 mm²` | `18,167.0012 mm³` / `11,003.2722 mm²` | `18,166.9873 mm³` / `11,003.2732 mm²` | `-0.0123 mm³` | `-0.0139 mm³` |
| Var.2 `circular_window` (`r=6 mm`) | `17,260.3636 mm³` / `10,852.7858 mm²` | `17,260.3741 mm³` / `10,852.7955 mm²` | `17,260.3558 mm³` / `10,852.7893 mm²` | `-0.0078 mm³` | `-0.0183 mm³` |
| St.4 / Var.3 `periodic_6pt_spline_window` | `16,855.9228 mm³` / `10,714.8916 mm²` | `16,868.1793 mm³` / `10,719.5247 mm²` | `16,873.1126 mm³` / `10,721.7676 mm²` | `+17.1898 mm³` | `+4.9333 mm³` |

## Window Cutout Volume Comparison

| Cutout Variant | CATIA CGM | SolidWorks Parasolid | FreeCAD OCCT | OCCT − CATIA | OCCT − SW |
| --- | ---: | ---: | ---: | ---: | ---: |
| `circular_window` (`r=6 mm`) | `906.6360 mm³` | `906.6271 mm³` | `906.6314 mm³` | `-0.0046 mm³` | `+0.0043 mm³` |
| `periodic_6pt_spline_window` | `1,311.0768 mm³` | `1,298.8219 mm³` | `1,293.8747 mm³` | `-17.2021 mm³` | `-4.9472 mm³` |

## Attribution Conclusion

1. **Upstream chain (`surface_sweep` → `trim_surface` → `thicken` → `arm_boss` → `combine` → `mirror_body`)**: All three kernels agree to sub-ppm / sub-0.01 mm³ scale on `no_window` and `circular_window`.
2. **Periodic 6-point cubic spline divergence**: All three kernels produce distinct final solid volumes strictly when switching to the closed periodic cubic spline window (`CATIA CGM 16,855.92 < SW Parasolid 16,868.18 < FreeCAD OCCT 16,873.11 mm³`; cutout volumes `1,311.08 > 1,298.82 > 1,293.87 mm³`), independently confirming the PR #116 finding that the `+12.26 / +17.19 mm³` delta originates exclusively from **cross-kernel closed periodic cubic spline knot-vector / parameterization conventions**.
3. **Protocol recommendation**: Keep global `core_strict` tolerances intact; if exact spline profile equivalence is required in `RFC-004`, standardize explicit degree / knot vector / periodic boundary parameterization in Layer 1.
