# `CrossCAD-IR v1.4.6` 千件闭环复测与 `RFC-004 (Profile 1.5.0)` 实证评估书（`BENCH-M6.1`）

- **评估基线**：[`CrossCAD-IR v1.4.6`](https://github.com/wudahua/CrossCAD-IR/releases/tag/v1.4.6)（`8fde7fa7`）+ [`MCP_FreeCAD_MechDog v0.6.6`](https://github.com/wudahua/MCP_FreeCAD_MechDog/releases/tag/v0.6.6)（`4ac1cee3`）+ FreeCAD `1.1.1` / OCCT `7.8.1`
- **抽样种子与零入库声明**：`seed = 20261231`（`DeepCAD 500` + `FreeCAD-library 300 @ 398e284626` + `Fusion 360 Gallery 200 [CC-BY-NC-4.0]`），**零外部 CAD 模型文件入库**。
- **数据来源**：
  - 本期新产（`v1.4.6`）：[batch_1000_v146/SUMMARY.md](batch_1000_v146/SUMMARY.md)
  - 历史只读基线：[batch_1000_v142/SUMMARY.md](batch_1000_v142/SUMMARY.md) · [batch_1000_v145/SUMMARY.md](batch_1000_v145/SUMMARY.md) · [rfc004_empirical_assessment_v145.md](rfc004_empirical_assessment_v145.md) · [s12_occt_referee_v142.md](s12_occt_referee_v142.md)

---

## 一、`M3 → M6.1` 千件终榜五阶段演进总表（`sample_1000_seed20261231`）

| 指标 | M3 (`v0.4.0`) | M4 (`v0.4.2`) | M5 (`v1.4.2 / v0.5.1`) | M6 (`v1.4.5 / v0.6.4`) | **M6.1 (`v1.4.6 / v0.6.6`)** | 门禁 |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| 4 分片并发耗时 | 12m59s | 11m58s | 16m13s | 13m41s | **13m33s** *(最快 2.0)* | — |
| **`S1_transpiled` (Clean)** | 695/961 | 749/961 | 960/962 (99.79%) | 958/962 (99.58%) | **960/962 (99.79%)** | `≥ 960/962` ✅ |
| **`S4` 总榜 (Raw)** | 577/1,000 | 733/1,000 | 931/1,000 (93.10%) | 930/1,000 (93.00%) | **931/1,000 (93.10%)** | — |
| **`S4` 总榜 (Clean)** | 577/961 (60.04%) | 733/961 (76.27%) | 931/962 (96.78%) | 930/962 (96.67%) | **931/962 (96.78%)** | `≥ 931/962` ✅ |
| `DeepCAD` (500) | 443/500 | 500/500 | 500/500 (100.00%) | 500/500 (100.00%) | **500/500 (100.00%)** | `500/500` ✅ |
| `Fusion 360` (Clean) | 134/195 | 193/195 | 193/195 (98.97%) | 193/195 (98.97%) | **193/195 (98.97%)** | `≥ 193/195` ✅ |
| `FreeCAD-library` (Clean) | 0/266 | 40/266 | 238/267 (89.14%) | 237/267 (88.76%) | **238/267 (89.14%)** | `≥ 238/267` ✅ |
| `A_protocol_semantic` | 0 | 0 | 0 | 0 | **0** | `0` ✅ |
| `B_transpiler_or_exporter` | 266 | 212 | 2 | 4 | **2** *(仅 `FeaturePython`)* | — |
| `C_adapter_or_kernel` | 118 | 16 | 29 | 28 | **29** | — |
| `D_dirty_source_data` | 39 | 39 | 38 | 38 | **38** | — |
| `INFRA_FETCH_ERROR` | 0 | 0 | 0 | 0 | **0** | `0` ✅ |
| `SKETCH_INTENT_UNEXPORTED` | — | — | — | 0 | **0** | `0` ✅ |
| `EXPORT_UNDECLARED_VENDOR_FIELD` | — | — | — | 2 | **0** | `0` ✅ |

---

## 二、`BENCH-M6` 三件专项闭环核验（`v0.6.4 → v0.6.6`）

| `item_id` | M6 (`v1.4.5 / v0.6.4`) | **M6.1 (`v1.4.6 / v0.6.6`)** | 闭环结论 |
| --- | --- | --- | --- |
| `fc_085_profile_bosh_30x30mm` | `S4` 45s 超时（DogLeg `gp_Circ::SetRadius()` 非正半径） | **`S1–S4 PASS_CORE_STRICT`**（专项 `16.1s`；保留 `113/197` 约束，安全回滚 `84` 约束 + `2` 尺寸，`undecl_field=0`） | ✅ **超时彻底消除，恢复严格通过** |
| `fc_219_din127_class_b_m24gr` | `S1` 拦截 `EXPORT_UNDECLARED_VENDOR_FIELD`（`helix.left_handed`/`radius`） | **`S1–S3` 全绿，`undecl_field=0`**（专项 `5.1s`；`14/14` 约束 + `8/8` 尺寸保留；`S4` 为 `BASELINE_FAIL`, `vol_rel=2.36%`） | ✅ **未声明字段清零** |
| `fc_225_screw_tornillo_screw` | `S1` 拦截 `EXPORT_UNDECLARED_VENDOR_FIELD`（`helix.left_handed`/`radius`） | **`S1–S3` 全绿，`undecl_field=0`**（专项 `10.1s`；`S4` 为 `OCCT_DEGENERATE_CURVE` 边锚点 `best_dist=inf`） | ✅ **未声明字段清零** |

---

## 三、2.0 草图设计意图覆盖对比（`v1.4.5 → v1.4.6`，`FreeCAD-library`）

| 指标 | M6 (`v1.4.5 / v0.6.4`) | **M6.1 (`v1.4.6 / v0.6.6`)** | 差异与说明 |
| --- | ---: | ---: | --- |
| `models_with_sketch_intent` | 223 | **225** | `+2`（`fc_085` + `fc_219` 完整落账） |
| `sketches_total` (`fully_defined_sketches`) | 400 (138) | **409 (138)** | `+9` 张草图，全约束保持 `138` |
| `constraints`（`Src → Exp → Ret / RB`） | 6,300 → 5,855 → 5,571 / 6 | **6,332 → 5,882 → 5,698 / 90** | **`+127` 保留约束**；`84/90` RB 来自 `fc_085` 安全熔断回滚 |
| `dimensions`（`Src → Exp → Ret / RB`） | 1,585 → 1,576 → 1,548 / 0 | **1,598 → 1,588 → 1,543 / 15** | `fc_085` 回滚 `2` 条，其余安全回滚避免破坏几何 |
| `dropped_external_relations` | 454 | **460** | `+6` |
| `dropped_unsupported_anchors` | 441 | **445** | `+4`（为 `RFC-004 P0-3` 统计基础） |
| `SKETCH_INTENT_UNEXPORTED` | 0 | **0** | **100% 零静默丢失** |
| `undeclared_vendor_field_count` | 2 | **0** | **全局归零** |

> `DeepCAD`（`1,043` 草图）与 `Fusion 360`（`707` 草图）维持 `source_intent_available: false`，零伪造约束或 `fix`。

---

## 四、残余 31 件非 PASS 样本分类与 `RFC-004` 各候选项预期收益估算

当前 `sample_1000` 有效分母 `962` 中仅余 **`31` 件**未通过（`2 B` + `29 C`），按根因逐类映射到 `RFC-004`（`P0-1a`..`P1-3`）预期收益：

| 失败聚类 | 数量 | 代表样本 | 实测错误特征 | 对应 `RFC-004` 候选项 | 预期收益评估 |
| --- | ---: | --- | --- | --- | --- |
| **链轮与齿盘阵列**（`sprocket` / `plate_wheel`） | **10** | `fc_028`, `fc_056`, `fc_155`, `fc_174`, `fc_213`, `fc_235`, `fc_239`, `fc_241`（超时）, `fc_252`, `fc_271` | `vol_rel 3.7%–22.3%`，含 `Pad → PolarPattern → Groove → Pad001 → Pocket` | 主要非协议缺口 | **端侧优化为主**（FreeCAD 导出/重建阵列轴与局部特征顺序精度，不需改 Profile 1.5）；预计端侧修复后可追回 **8–10 件** |
| **ISO 4762 螺钉临界误差** | **8** | `fc_016`, `fc_045`, `fc_135`, `fc_150`, `fc_221`, `fc_260`, `fc_263`, `fc_266` | `vol_rel = 1.03e-4 – 1.45e-4`（仅略超 `core_strict` `1.00e-4` 阈值） | 主要非协议缺口 | **端侧离散/倒角精度为主**（或排查 `revolve` 细分/倒角微差），预计端侧微调可追回 **8 件** |
| **复合多特征偏差** | **6** | `fc_015_led_holder`, `fc_109_feeder_pulley_9mm`, `fc_142_t_type_square_nut`, `fc_209_zaxis_coupling_5x8mm`, `fc_246_nyloc-nut_m3`, `fc_273_lm8uu` | `vol_rel 2.7%–97.9%`（如 `fc_273_lm8uu` 精确 `50.0%` 疑为对称/镜像单半体） | **`P0-1b`**（非对称双侧/双向薄壁）· **`P0-2`**（`region_anchors`） | 部分可能受益于 `P0-1b` / `P0-2`（预计 **1–3 件**），其余为导出器布尔/镜像语义核对 |
| **`helix` / `edgeAnchor` 接缝失配** | **3** | `fc_219_din127_class_b_m24gr` (`2.36%`), `fc_225_screw_tornillo_screw` (`best_dist=inf`), `fc_094_sk08` (`best_dist=inf`) | `Edge anchor failed to match within 2.0 mm` 与 `helix` 扫掠体积偏差 `2.36%` | **`P1-2`**（`edgeAnchor.full_loop` + `adjacent_normals`）· **`P1-1`**（`sweep` 扭转检查） | 直接受益于 **`P1-2`** 消除跨核/圆柱接缝裂边失配，预计可追回 **2–3 件** |
| **脚本自定义对象**（`Part::FeaturePython`） | **2** | `fc_054_led_holder_plug`, `fc_186_gt2pulley` | `GAP_UNSUPPORTED_FEATURE_TREE` | **`P1-3`**（`base_brep` 混合基座，仅可选） | 纯参数化 `L3` 下属合理 Non-Goal；若启用 `hybrid_brep` 可纳管 **2 件** |
| **`Fusion 360` 源退化** | **2** | `f360_107573_b6e2ab64_0001`, `f360_133564_b5340c41_0004` | `RuntimeError: Bnd_Box is void` | 无（源几何退化） | **0 件** |

### 对 `RFC-004` Stage 1 的综合建议
- **`P0-3`（`virtual_sharp` 虚拟交点）**：虽然不直接改变 3D 几何 S4 计数，但千件野生库已记录 **`445` 条 `dropped_unsupported_anchors`** 与 **`460` 条 `dropped_external_relations`**，是提升 2.0 草图约束保真度（向 `98%+` 迈进）最明确的数据支撑项。
- **`P1-2`（`edgeAnchor.full_loop` + `adjacent_normals`）**：直接对应 `fc_094_sk08` 与 `fc_225_screw_tornillo_screw` 两例 `best_dist=inf` 真实野生失配。
- **`P0-1a` / `P0-1b` / `P0-2` / `P1-1` / `P1-3`**：千件野生库中虽大多不触发 `A_protocol_semantic`（`0`），但在商业四核复杂工程件与混合模型上仍有明确刚需，建议按四核 SDK 会签结论稳步推进 Draft `profile-1.5.0.json`。
- **最立竿见影的千件 S4 冲刺（`96.78% → 98.5%+`）**：仍集中在 `MCP_FreeCAD_MechDog` 端侧修复 `10` 例 `sprocket` 阵列精度 + `8` 例 `iso4762` 临界 `1e-4` 误差。
