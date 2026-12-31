# `CrossCAD-IR` 千件开源模型压测终局报告与 `RFC-004` 实证需求评估书

- **评估基线**：[`CrossCAD-IR v1.4.2`](https://github.com/wudahua/CrossCAD-IR/releases/tag/v1.4.2)（`Profile 1.4.0`，40 个标准节点）
- **执行环境**：`wudahua/CrossCAD-IR-Bench` + [`MCP_FreeCAD_MechDog v0.5.1`](https://github.com/wudahua/MCP_FreeCAD_MechDog/releases/tag/v0.5.1)（`e31a513e`）+ FreeCAD `1.1.1` / OCCT `7.8.1`
- **抽样种子与零入库声明**：`seed = 20261231`（`DeepCAD 500` + `FreeCAD-library 300 @ 398e284626` + `Fusion 360 Gallery 200 [CC-BY-NC-4.0]`），**零外部 CAD 模型文件入库**。
- **数据来源**：
  - [batch_300_v142/SUMMARY.md](batch_300_v142/SUMMARY.md)
  - [batch_1000_v142/SUMMARY.md](batch_1000_v142/SUMMARY.md)
  - [s12_occt_referee_v142.md](s12_occt_referee_v142.md)

---

## 一、`M2 → M3 (v0.4.0) → M4 (v0.4.2) → M5 (v0.5.1)` 四阶段跃迁总表

### 1.1 `sample_300_seed20261231`（300 件固定基准）

| 指标 | M2 (`97ade746`) | M3 (`v0.4.0 @ e5fbf36d`) | M4 (`v0.4.2 @ dab93fbb`) | **M5 (`v0.5.1 @ e31a513e`)** | 总跃迁（M2→M5） |
| --- | ---: | ---: | ---: | ---: | ---: |
| `S1_transpiled` | 160/300 (53.33%) | 208/300 (69.33%) | 222/300 (74.00%) | **285/300 (95.00% / 99.30% clean)** | **+125 (+41.67 pp)** |
| `S4_l3_reloaded_match` (Raw) | 144/300 (48.00%) | 172/300 (57.33%) | 215/300 (71.67%) | **277/300 (92.33%)** | **+133 (+44.33 pp)** |
| `S4_l3_reloaded_match` (Clean) | 144/289 (49.83%) | 172/287 (59.93%) | 215/287 (74.91%) | **277/287 (96.52%)** | **+133 (+46.69 pp)** |
| `DeepCAD` (150) | 112/150 (74.67%) | 134/150 (89.33%) | 150/150 (100.00%) | **150/150 (100.00%)** | **+38 (+25.33 pp)** |
| `Fusion 360 Gallery` (60) | 32/60 (53.33%) | 38/60 (63.33%) | 55/60 (91.67% / 94.83% clean) | **55/60 (91.67% / 94.83% clean)** | **+23 (+38.34 pp)** |
| `FreeCAD-library` (90) | 0/79 clean (0.00%) | 0/79 clean (0.00%) | 10/79 clean (12.66%) | **72/79 clean (91.14%)** | **+72 (+91.14 pp)** |
| `A_protocol_semantic` | 50 *(假阳性)* | 0 | 0 | **0** | **-50** |
| `B_transpiler_or_exporter` | 79 | 79 | 65 | **2** | **-77 (-97.47%)** |
| `C_adapter_or_kernel` | 16 | 36 | 7 | **8** | **-8** |
| `D_dirty_source_data` | 11 | 13 | 13 | **13** | +2 |
| `INFRA_FETCH_ERROR` | 0 | 0 | 0 | **0** | 0 |

### 1.2 `sample_1000_seed20261231`（1,000 件终极终榜）

| 指标 | M3 (`v0.4.0 @ e5fbf36d`) | M4 (`v0.4.2 @ dab93fbb`) | **M5 (`v0.5.1 @ e31a513e`)** | 总跃迁（M3→M5） |
| --- | ---: | ---: | ---: | ---: |
| 4 分片并发总耗时 | 12m59s | 11m58s | **16m13s** | +3m14s |
| `S1_transpiled` | 695/1,000 (69.50%) | 749/1,000 (74.90%) | **960/1,000 (96.00% / 99.79% clean)** | **+265 (+26.50 pp)** |
| `S4_l3_reloaded_match` (Raw) | 577/1,000 (57.70%) | 733/1,000 (73.30%) | **931/1,000 (93.10%)** | **+354 (+35.40 pp)** |
| `S4_l3_reloaded_match` (Clean) | 577/961 (60.04%) | 733/961 (76.27%) | **931/962 (96.78%)** | **+354 (+36.74 pp)** |
| **`DeepCAD` (500)** | 443/500 (88.60%) | 500/500 (100.00%) | **500/500 (100.00%)** | **+57 (+11.40 pp)** |
| **`Fusion 360 Gallery` (200)** | 134/200 (67.00% / 68.72% clean) | 193/200 (96.50% / 98.97% clean) | **193/200 (96.50% / 98.97% clean)** | **+59 (+29.50 pp)** |
| **`FreeCAD-library` (300)** | 0/266 clean (0.00%) | 40/266 clean (15.04%) | **238/267 clean (89.14%)** | **+238 (+89.14 pp)** |
| `A_protocol_semantic` | 0 | 0 | **0** | 0 |
| `B_transpiler_or_exporter` | 266 | 212 | **2** | **-264 (-99.25%)** |
| `C_adapter_or_kernel` | 118 | 16 | **29** | **-89 (-75.42%)** |
| `D_dirty_source_data` | 39 | 39 | **38** | -1 |
| `INFRA_FETCH_ERROR` | 0 | 0 | **0** | 0 |

---

## 二、瓶颈精准拆解（1,000 件 `v0.5.1` 满血数据）

### 2.1 `B_transpiler_or_exporter`（仅余 **2 件**，较 M4 骤降 **`99.06%`**！）
在 M4 时代高达 `212` 件的 `B_transpiler_or_exporter` 拦截项，经 `MCP_FreeCAD_MechDog v0.5.0/v0.5.1` 修复旧链 `Part::*` 基体、原子 `[sketch, feature]` 与 `Part::Extrusion` 回退 `Dir.Length` 后，**仅剩 2 件 `Part::FeaturePython`**：

| FreeCAD `TypeId` | 记录数 | 样本 ID | 性质 |
| --- | ---: | --- | --- |
| `Part::FeaturePython` | **2** | `fc_054_led_holder_plug`, `fc_186_gt2pulley` | 第三方脚本化自定义特征对象（`GAP_UNSUPPORTED_FEATURE_TREE`） |

> **关键实证**：`FreeCAD-library` 野生 `.FCStd` 的 `S1→S2→S3` 合法导出率已达 **`265/267 = 99.25%`**，千件总表 `S1→S3` 清洁通过率高达 **`960/962 = 99.79%`**——**零 `L0_EXPORT_INVALID`，零 `A_protocol_semantic`！**

### 2.2 `C_adapter_or_kernel`（仅余 **29 件**，占原始样本 `2.90%`）
| 子原因码 | 数据集 | 数量 | 含义与代表样本 |
| --- | --- | ---: | --- |
| `BASELINE_FAIL` | `freecad_library` | 24 | 野生螺钉/链轮/led_holder 往返重建误差超 `core_strict` 容差（如 `fc_015_led_holder`, `fc_016_screw_m5x65_iso4762_`, `fc_028_sprocket_iso606_simp`） |
| `OCCT_DEGENERATE_CURVE` | `freecad_library` | 2 | `fc_094_sk08`, `fc_225_screw_tornillo_screw`（退化曲线边界） |
| `OCCT_OTHER_BUILD_ERROR` | `fusion360_gallery` | 2 | `f360_107573_b6e2ab64_0001`, `f360_133564_b5340c41_0004`（极端自交/零厚度特征边界） |
| `OCCT_OTHER_BUILD_ERROR` | `freecad_library` | 1 | `fc_241_sprocket_iso606_simp` |

### 2.3 节点覆盖实况（`sample_1000` `v0.5.1`）
较 M4 的 `7` 种节点类型，本次实测扩展至 **`14` 种标准节点类型**并大规模取得 S4 通过：
- `sketch`: `2,157` 次（S4 通过样本含 `2,051` 次）
- `extrude`: `2,063` 次（S4 通过样本含 `1,991` 次）
- `revolve`: `84` 次（S4 通过 `60` 次！）
- `chamfer`: `21` 次（S4 通过 `10` 次！）
- `fillet`: `8` 次（S4 通过 **`8/8`**！）
- `combine`: `20` 次（S4 通过 `7` 次！）
- `mirror`: `3` 次（S4 通过 **`3/3`**！）
- `mirror_body`: `1` 次（S4 通过 **`1/1`**！）
- `circular_pattern`: `11` 次（S4 通过 `1` 次）
- `sweep`: `4`、`helix`: `2`、`linear_pattern`: `2`、`loft`: `2`、`hole`: `1`（均已成功导出并通过 L0/L2 编译，待后续专项收敛 `BASELINE_FAIL`）

---

## 三、核心治理结论：**现阶段是否需要开启 `RFC-004 (Profile 1.5)`？**

> **结论在 `96.78%` 千件清洁通过率下进一步得到压倒性证实：`CrossCAD-IR Profile 1.4.0` 主干契约非常稳固，现阶段不需要为了基础实体词表开启破坏性的 `RFC-004 (Profile 1.5)`。**

**三项实证依据**：
1. **千件真实开源长尾零协议阻塞**：在 `DeepCAD 500 + FreeCAD-library 300 + Fusion 360 200` 共 `1,000` 件样本中，`A_protocol_semantic = 0`；清洁样本总体 `S4` 通过率达 **`931/962 = 96.78%`**（`DeepCAD 100.00%`、`Fusion 360 98.97%`、`FreeCAD-library 89.14%`），`S1–S3` 合法编译率高达 **`960/962 = 99.79%`**。
2. **M4→M5 实践彻底验证了瓶颈在导出器而非协议层**：`MCP_FreeCAD_MechDog v0.5.0/v0.5.1` 仅修补逆向导出器与旧链逻辑，未改动 `CrossCAD-IR 1.4.0` 一行协议代码，即令 `FreeCAD-library` 从 **`15.04%` 飙升至 `89.14%`（`+74.10 pp`）**，`B_transpiler_or_exporter` 从 `212` 件清零至仅 `2` 件脚本化对象。
3. **两项值得纳入 `RFC-004` 长期候选池（小步增量，非紧急阻塞）的协议议题**：
   - **候选 1（高价值 / 有 `S12` 三核实证）**：**闭合周期三次样条的显式参数化约定**（[`cand_01_periodic_cubic_spline.json`](../manifests/rfc004_candidates/cand_01_periodic_cubic_spline.json)）——`S12` 三核实测确认非样条几何 `< 0.8 ppm`，唯独 6 点闭合周期样条分化为 `CATIA CGM 16,855.92 < SW Parasolid 16,868.18 < FreeCAD OCCT 16,873.11 mm³`（最大差 `+17.19 mm³`）。若未来强要求跨内核样条精确等价，建议在 Layer 1 增补可选 `degree`、`periodic`、`parameterization`、`knots` 字段。
   - **候选 2（中低频 / 语义完备性）**：**单节点非对称双侧拉伸**（[`cand_02_two_sides_asymmetric_cut.json`](../manifests/rfc004_candidates/cand_02_two_sides_asymmetric_cut.json)）——仅在涉及布尔耦合 `Cut`/`Join`/`Intersect` 的非对称双侧拉伸时无法无损拆解为单步 `extrude`；本次 1,000 件抽样中 `0` 命中，保留作为候选项即可。

## 四、建议下一阶段工程优先级（Phase 7.5+）
1. **P0（几何精度收尾）**：定向排查残余 `24` 例 `FreeCAD-library` `BASELINE_FAIL`（集中于 `sprocket`、`iso4762` 螺钉、`led_holder` 等含 `circular_pattern` / `revolve` / `sweep` / `loft` 复合件），有望推动 `FreeCAD-library` 冲向 `95%+`、千件总榜 `98%+`。
2. **P1（协议层精细化 `RFC-004` 预研）**：以 [`manifests/rfc004_candidates/`](../manifests/rfc004_candidates/README.md) 中两份零外部血缘 MIT 合成最小复现样件作为讨论起点，按需评审闭合周期三次样条显式节点矢量方案。
3. **P2（数据多样性）**：后续若需更广的曲面/装配压测，可在获得更大规模开源数据集授权后启用本仓已备妥的 `benchmark-batch.yml` 4 分片云端矩阵。
