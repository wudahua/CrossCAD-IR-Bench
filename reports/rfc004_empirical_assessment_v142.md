# `CrossCAD-IR` 千件开源模型压测终局报告与 `RFC-004` 实证需求评估书

- **评估基线**：[`CrossCAD-IR v1.4.2`](https://github.com/wudahua/CrossCAD-IR/releases/tag/v1.4.2)（`Profile 1.4.0`，40 个标准节点）
- **执行环境**：`wudahua/CrossCAD-IR-Bench` + [`MCP_FreeCAD_MechDog v0.4.2`](https://github.com/wudahua/MCP_FreeCAD_MechDog/releases/tag/v0.4.2)（`dab93fbb`）+ FreeCAD `1.1.1` / OCCT `7.8.1`
- **抽样种子与零入库声明**：`seed = 20261231`（`DeepCAD 500` + `FreeCAD-library 300 @ 398e284626` + `Fusion 360 Gallery 200 [CC-BY-NC-4.0]`），**零外部 CAD 模型文件入库**。
- **数据来源**：
  - [batch_300_v142/SUMMARY.md](batch_300_v142/SUMMARY.md)
  - [batch_1000_v142/SUMMARY.md](batch_1000_v142/SUMMARY.md)
  - [s12_occt_referee_v142.md](s12_occt_referee_v142.md)

---

## 一、`M2 → M3 (v0.4.0) → M4 (v0.4.2)` 三阶段跃迁总表

### 1.1 `sample_300_seed20261231`（300 件固定基准）

| 指标 | M2 (`97ade746`) | M3 (`v0.4.0 @ e5fbf36d`) | **M4 (`v0.4.2 @ dab93fbb`)** | 总跃迁 |
| --- | ---: | ---: | ---: | ---: |
| `S1_transpiled` | 160/300 (53.33%) | 208/300 (69.33%) | **222/300 (74.00%)** | **+62 (+20.67 pp)** |
| `S4_l3_reloaded_match` (Raw) | 144/300 (48.00%) | 172/300 (57.33%) | **215/300 (71.67%)** | **+71 (+23.67 pp)** |
| `S4_l3_reloaded_match` (Clean) | 144/289 (49.83%) | 172/287 (59.93%) | **215/287 (74.91%)** | **+71 (+25.08 pp)** |
| `DeepCAD` (150) | 112/150 (74.67%) | 134/150 (89.33%) | **150/150 (100.00%)** | **+38 (+25.33 pp)** |
| `Fusion 360 Gallery` (60) | 32/60 (53.33%) | 38/60 (63.33%) | **55/60 (91.67% / 94.83% clean)** | **+23 (+38.34 pp)** |
| `FreeCAD-library` (90) | 0/79 clean (0.00%) | 0/79 clean (0.00%) | **10/79 clean (12.66%)** | **+10 (+12.66 pp)** |
| `A_protocol_semantic` | 50 *(假阳性)* | 0 | **0** | **-50** |
| `B_transpiler_or_exporter` | 79 | 79 | **65** | **-14** |
| `C_adapter_or_kernel` | 16 | 36 | **7** | **-9** |
| `D_dirty_source_data` | 11 | 13 | **13** | +2 |
| `INFRA_FETCH_ERROR` | 0 | 0 | **0** | 0 |

### 1.2 `sample_1000_seed20261231`（1,000 件终极终榜）

| 指标 | M3 (`v0.4.0 @ e5fbf36d`) | **M4 (`v0.4.2 @ dab93fbb`)** | 总跃迁 |
| --- | ---: | ---: | ---: |
| 4 分片并发总耗时 | 12m59s | **11m58s** | **-1m01s** |
| `S1_transpiled` | 695/1,000 (69.50%) | **749/1,000 (74.90%)** | **+54** |
| `S4_l3_reloaded_match` (Raw) | 577/1,000 (57.70%) | **733/1,000 (73.30%)** | **+156 (+15.60 pp)** |
| `S4_l3_reloaded_match` (Clean) | 577/961 (60.04%) | **733/961 (76.27%)** | **+156 (+16.23 pp)** |
| **`DeepCAD` (500)** | 443/500 (88.60%) | **500/500 (100.00%)** | **+57 (+11.40 pp)** |
| **`Fusion 360 Gallery` (200)** | 134/200 (67.00% / 68.72% clean) | **193/200 (96.50% / 98.97% clean)** | **+59 (+29.50 pp)** |
| **`FreeCAD-library` (300)** | 0/266 clean (0.00%) | **40/266 clean (15.04%)** | **+40 (+15.04 pp)** |
| `A_protocol_semantic` | 0 | **0** | 0 |
| `B_transpiler_or_exporter` | 266 | **212** | **-54** |
| `C_adapter_or_kernel` | 118 | **16** | **-102 (-86.44%)** |
| `D_dirty_source_data` | 39 | **39** | 0 |
| `INFRA_FETCH_ERROR` | 0 | **0** | 0 |

---

## 二、瓶颈精准拆解（1,000 件满血数据）

### 2.1 `B_transpiler_or_exporter`（212 件，全部在 `FreeCAD-library`）
`FreeCAD-library` 野生 `.FCStd` 被 `GAP_UNSUPPORTED_FEATURE_TREE` 拦截的 Top `TypeId`（共 91 条带诊断记录）：

| FreeCAD `TypeId` | 出现记录数 | 占标记记录比例 | `CrossCAD-IR 1.4.0` 是否已有对应节点？ |
| --- | ---: | ---: | --- |
| `PartDesign::Pocket` | **66** | **72.53%** | **已有** (`extrude(operation="cut")`) |
| `PartDesign::Pad` | **15** | **16.48%** | **已有** (`extrude(operation="boss")`) |
| `PartDesign::Revolution` | 5 | 5.49% | **已有** (`revolve`) |
| `PartDesign::Chamfer` | 4 | 4.40% | **已有** (`chamfer`) |
| `PartDesign::Fillet` | 4 | 4.40% | **已有** (`fillet`) |
| `Part::Sweep` | 1 | 1.10% | **已有** (`sweep`) |
| `PartDesign::LinearPattern` | 1 | 1.10% | **已有** (`linear_pattern`) |
| `PartDesign::MultiTransform` | 1 | 1.10% | 可组合展开为现有阵列/镜像节点 |
| `PartDesign::Pocket:UpToFace` / `UpToFirst` | 2 | 2.20% | **已有** (`end: "up_to_surface"` / `"up_to_next"`) |

> **关键实证**：**几乎全部**野生 `.FCStd` 拦截项（尤其是合计占 `89%+` 的 `Pocket` / `Pad` / `Revolution` / `Chamfer` / `Fillet`）**均为 `exporter.py` 逆向导出器覆盖边界（`B_transpiler_or_exporter`），而非 `CrossCAD-IR 1.4.0` 词表缺失！**

### 2.2 `C_adapter_or_kernel`（仅残余 16 件，较 M3 骤降 `86.44%`）
| 子原因码 | 数据集 | 数量 | 含义与去向 |
| --- | --- | ---: | --- |
| `BASELINE_FAIL` | `freecad_library` | 14 | 野生链轮/型材/螺母往返重建误差超 `core_strict` 容差（多为 `revolve` / `circular_pattern` 复合件，待逐件排查源/重建锚点） |
| `OCCT_OTHER_BUILD_ERROR` | `fusion360_gallery` | 2 | `f360_107573_b6e2ab64_0001` 与 `f360_133564_b5340c41_0004`（极端自交/零厚度特征边界） |

### 2.3 节点覆盖实况（`sample_1000`）
- `sketch`: `1,831` 次（S4 通过样本含 `1,786` 次）
- `extrude`: `1,822` 次（S4 通过样本含 `1,786` 次）
- `circular_pattern` / `revolve`: 各 `9` 次；`chamfer` / `fillet` / `hole`: 各 `1` 次（来自 `FreeCAD-library` 野生导出，当前 `0` S4 通过，与 `14` 件 `BASELINE_FAIL` 高度重合，是下一步 FreeCAD 端最直接的工程收益点）。

---

## 三、核心治理结论：**现阶段是否需要开启 `RFC-004 (Profile 1.5)`？**

> **明确结论：`CrossCAD-IR Profile 1.4.0` 主干契约非常稳固，现阶段不需要为了“补齐基础实体词表”而急于开启破坏性的 `RFC-004 (Profile 1.5)`。**

**三项实证依据**：
1. **千件真实开源长尾零协议阻塞**：在 `DeepCAD 500 + FreeCAD-library 300 + Fusion 360 200` 共 `1,000` 件样本中，`A_protocol_semantic = 0`；**`DeepCAD 500/500 (100.00%)`** 与 **`Fusion 360 193/195 clean (98.97%)`** 全部在 `crosscad-ir/1.4` 词表内无损编译重载通过。
2. **最大剩余空间在端侧导出器而非协议层**：`FreeCAD-library` 未通过的 `226` 件有效样本中，`91` 件带诊断的 `GAP_UNSUPPORTED_FEATURE_TREE` 高达 **`72.53%`** 为 `PartDesign::Pocket`、`16.48%` 为 `PartDesign::Pad`——优先扩展 `MCP_FreeCAD_MechDog` 的 `exporter.py`（补齐 `Pocket`/`Pad`/`Revolution`/`Chamfer`/`Fillet` 及多体锚点）就能带来立竿见影的往返通过率跃升。
3. **两项真正值得纳入 `RFC-004` 长期候选池（小步增量，非紧急阻塞）的协议议题**：
   - **候选 1（高价值 / 有 `S12` 三核实证）**：**闭合周期三次样条的显式参数化约定**（[`cand_01_periodic_cubic_spline.json`](../manifests/rfc004_candidates/cand_01_periodic_cubic_spline.json)）——`S12` 三核实测确认非样条几何 `< 0.8 ppm`，唯独 6 点闭合周期样条分化为 `CATIA CGM 16,855.92 < SW Parasolid 16,868.18 < FreeCAD OCCT 16,873.11 mm³`（最大差 `+17.19 mm³`）。若未来强要求跨内核样条精确等价，建议在 Layer 1 增补可选 `degree`、`periodic`、`parameterization`、`knots` 字段。
   - **候选 2（中低频 / 语义完备性）**：**单节点非对称双侧拉伸**（[`cand_02_two_sides_asymmetric_cut.json`](../manifests/rfc004_candidates/cand_02_two_sides_asymmetric_cut.json)）——仅在涉及布尔耦合 `Cut`/`Join`/`Intersect` 的非对称双侧拉伸时无法无损拆解为单步 `extrude`；本次 1,000 件抽样中出现频次极低（`0` 命中），建议保留作为 `RFC-004` 候选项而无需单独催促发版。

## 四、建议下一阶段工程优先级（Phase 7+）
1. **P0（端侧导出器最大收益）**：`MCP_FreeCAD_MechDog` `exporter.py` 扩展支持野生 `PartDesign::Pocket` / `Pad` / `Revolution` / `Chamfer` / `Fillet` 与修复 `14` 件 `BASELINE_FAIL`（`sprocket`/`profile`/`nut`），随后在本仓一键重刷 `sample_1000` 即可验证 `FreeCAD-library` 跃升至 `60%+`。
2. **P1（协议层精细化 `RFC-004` 预研）**：以 [`manifests/rfc004_candidates/`](../manifests/rfc004_candidates/README.md) 中两份零外部血缘 MIT 合成最小复现样件作为讨论起点，按需评审闭合周期三次样条显式节点矢量方案。
3. **P2（数据多样性）**：后续若需更广的圆角/倒角/旋转/孔特征压测，可在拿到 `Autodesk` 官方 S3 恢复或 `AI4Manufacturing/deepcad` 原始 `cad_json` 授权后，再启用本仓已备妥的 `benchmark-batch.yml` 4 分片云端矩阵。
