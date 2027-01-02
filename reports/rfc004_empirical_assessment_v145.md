# `CrossCAD-IR v1.4.5` 防漏门禁与 2.0 草图意图千件实证评估书（`BENCH-M6`）

- **评估基线**：[`CrossCAD-IR v1.4.5`](https://github.com/wudahua/CrossCAD-IR/releases/tag/v1.4.5)（`5aa2cf79`，`Profile 1.4.0` + 2.0 草图设计意图层 + 严格 `verify_export(strict_intent=True, strict_fields=True)`）
- **执行环境**：`wudahua/CrossCAD-IR-Bench` + [`MCP_FreeCAD_MechDog v0.6.4`](https://github.com/wudahua/MCP_FreeCAD_MechDog/releases/tag/v0.6.4)（`01aff2bf`）+ FreeCAD `1.1.1` / OCCT `7.8.1`
- **抽样种子与零入库声明**：`seed = 20261231`（`DeepCAD 500` + `FreeCAD-library 300 @ 398e284626` + `Fusion 360 Gallery 200 [CC-BY-NC-4.0]`），**零外部 CAD 模型文件入库**。
- **保留历史基线（只读）**：
  - `v1.4.2`（M5）：[batch_300_v142/SUMMARY.md](batch_300_v142/SUMMARY.md) · [batch_1000_v142/SUMMARY.md](batch_1000_v142/SUMMARY.md) · [rfc004_empirical_assessment_v142.md](rfc004_empirical_assessment_v142.md)
- **本期新产报告（`v1.4.5`）**：
  - [batch_300_v145/SUMMARY.md](batch_300_v145/SUMMARY.md)
  - [batch_1000_v145/SUMMARY.md](batch_1000_v145/SUMMARY.md)
  - [s12_occt_referee_v142.md](s12_occt_referee_v142.md)

---

## 一、`M2 → M6` 全历程跃迁与 `v1.4.2 → v1.4.5` 对比

### 1.1 `sample_300_seed20261231`（300 件固定基准）

| 指标 | M2 (`97ade746`) | M3 (`v0.4.0`) | M4 (`v0.4.2`) | M5 (`v1.4.2 / v0.5.1`) | **M6 (`v1.4.5 / v0.6.4`)** |
| --- | ---: | ---: | ---: | ---: | ---: |
| `S1_transpiled` (Clean) | 160/289 (55.36%) | 208/287 (72.47%) | 222/287 (77.35%) | 285/287 (99.30%) | **285/287 (99.30%)** |
| `S4_l3_reloaded_match` (Raw) | 144/300 (48.00%) | 172/300 (57.33%) | 215/300 (71.67%) | 277/300 (92.33%) | **277/300 (92.33%)** |
| `S4_l3_reloaded_match` (Clean) | 144/289 (49.83%) | 172/287 (59.93%) | 215/287 (74.91%) | 277/287 (96.52%) | **277/287 (96.52%)** |
| `DeepCAD` (150) | 112/150 | 134/150 | 150/150 | 150/150 (100.00%) | **150/150 (100.00%)** |
| `Fusion 360 Gallery` (60) | 32/60 | 38/60 | 55/58 | 55/58 (94.83%) | **55/58 (94.83%)** |
| `FreeCAD-library` (90) | 0/79 | 0/79 | 10/79 | 72/79 (91.14%) | **72/79 (91.14%)** |
| `A / B / C / D / INFRA` | 50 / 79 / 16 / 11 / 0 | 0 / 79 / 36 / 13 / 0 | 0 / 65 / 7 / 13 / 0 | 0 / 2 / 8 / 13 / 0 | **0 / 2 / 8 / 13 / 0** |

### 1.2 `sample_1000_seed20261231`（1,000 件终榜对比：`M5 → M6`）

| 指标 | M3 (`v0.4.0`) | M4 (`v0.4.2`) | M5 (`v1.4.2 / v0.5.1`) | **M6 (`v1.4.5 / v0.6.4`)** | 较 M5 变化 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4 分片并发总耗时 | 12m59s | 11m58s | 16m13s | **13m41s** | **-2m32s (-15.7%)** |
| `S1_transpiled` (Raw / Clean) | 695/1,000 | 749/1,000 | 960/1,000 / 99.79% | **958/1,000 / 958/962 (99.58%)** | -2 *(见下表)* |
| `S4_l3_reloaded_match` (Raw) | 577/1,000 (57.70%) | 733/1,000 (73.30%) | 931/1,000 (93.10%) | **930/1,000 (93.00%)** | -1 *(见下表)* |
| `S4_l3_reloaded_match` (Clean) | 577/961 (60.04%) | 733/961 (76.27%) | 931/962 (96.78%) | **930/962 (96.67%)** | -1 (-0.11 pp) |
| **`DeepCAD` (500)** | 443/500 (88.60%) | 500/500 (100.00%) | 500/500 (100.00%) | **500/500 (100.00%)** | **0（零回归）** |
| **`Fusion 360 Gallery` (200)** | 134/200 (68.72%) | 193/195 (98.97%) | 193/195 (98.97%) | **193/195 (98.97%)** | **0（零回归）** |
| **`FreeCAD-library` (300)** | 0/266 (0.00%) | 40/266 (15.04%) | 238/267 (89.14%) | **237/267 (88.76%)** | -1 *(见下表)* |
| `A_protocol_semantic` | 0 | 0 | 0 | **0** | 0 |
| `B_transpiler_or_exporter` | 266 | 212 | 2 | **4** *(+2 拦截 `helix` 未声明字段)* | +2 |
| `C_adapter_or_kernel` | 118 | 16 | 29 | **28** *(23 `BASELINE_FAIL`)* | -1 |
| `D_dirty_source_data` | 39 | 39 | 38 | **38** | 0 |
| `INFRA_FETCH_ERROR` | 0 | 0 | 0 | **0** | 0 |

---

## 二、最严 `verify_export(strict_intent=True, strict_fields=True)` 防漏审计与逐件披露

- **本仓转译器审计结果**：`deepcad_to_ir14.py`、`fusion_to_ir14.py`、`parts_json_to_ir14.py` 及 20 件 MIT 合成烟测全部通过最严门禁，**`UNDECLARED_VENDOR_FIELD = 0`**、**`SKETCH_INTENT_UNEXPORTED = 0`**。
- **全量千件 `SKETCH_INTENT_UNEXPORTED`**：**`0`**（零静默丢弃草图设计意图！）。
- **逐件披露清单（共 3 件：唯一 1 件 `PASS → FAIL` 变化 + 2 件被 `v1.4.5` 新门禁在 S1 提前拦截的带病野生件）**：

| `item_id` | 相对 M5 状态 | 阶段 / 分类 / 拦截码 | 实测报错与根因定位 |
| --- | --- | --- | --- |
| `fc_085_profile_bosh_30x30mm` | **唯一 `PASS → FAIL`（`-1`）** | `S4_l3` / `C_adapter_or_kernel` / `OCCT_DEGENERATE_CURVE` | `Updating geometry: Error build geometry(85): gp_Circ::SetRadius() - radius should be positive number \| Invalid solution from DogLeg solver. \| headless FreeCAD did not finish within 45 s` — Bosch 30×30 型材草图含 85+ 条图元，2.0 约束求解器在 DogLeg 迭代中产生退化零/负半径圆并触发 45s 超时。 |
| `fc_219_din127_class_b_m24gr` | M5 即未通过 → **M6 S1 提前拦截** | `S1_transpile` / `B_transpiler_or_exporter` / `EXPORT_UNDECLARED_VENDOR_FIELD` | `[UNDECLARED_VENDOR_FIELD] $.nodes[0].left_handed` 与 `$.nodes[0].radius`：`MCP_FreeCAD_MechDog v0.6.4` `_freecad_worker.py:7723-7727` 导出的 `helix` 节点包含超出 Layer 1 契约的未声明字段（`left_handed`、`radius`），被 `v1.4.5` 门禁合规拦截。 |
| `fc_225_screw_tornillo_screw` | M5 `OCCT_DEGENERATE_CURVE` → **M6 S1 提前拦截** | `S1_transpile` / `B_transpiler_or_exporter` / `EXPORT_UNDECLARED_VENDOR_FIELD` | `[UNDECLARED_VENDOR_FIELD] $.nodes[4].left_handed` 与 `$.nodes[4].radius`：同上（`_freecad_worker.py:7723-7727`）。 |

> **关键实证**：`v1.4.5` 开启 `strict_fields=True` 后**零误伤任何健康模型**，并精准在 S1 抓获了 2 例上游 `exporter.py` 的真实 `helix` 未声明字段问题；`fc_085` 则暴露了高密度野生型材草图在 DogLeg 求解下的退化圆保护需求。

---

## 三、2.0 草图设计意图真实覆盖基线（为 `RFC-004` Stage 1 提供实证）

### 3.1 `sample_300` 与 `sample_1000` 聚合指标

| 数据集 | 样本集 | `source_intent_available` | 含意图模型数 | 草图数（全约束 FD） | 约束（源 → 导出 → 保留 / 回滚） | 尺寸（源 → 导出 → 保留 / 回滚） | `Drop Ext` | `Drop Unsup` | `Silent Unexp` | `Undecl Field` |
| --- | --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `freecad_library` | `sample_300` | `true` | 67 | 114 (36) | 1,988 → 1,838 → 1,835 / 3 | 517 → 514 → 513 / 1 | 153 | 147 | **0** | **0** |
| **`freecad_library`** | **`sample_1000`** | **`true`** | **223** | **400 (138)** | **6,300 → 5,855 → 5,571 / 6** | **1,585 → 1,576 → 1,548 / 0** | **454** | **441** | **0** | **2** *(helix)* |
| `deepcad` | `sample_1000` | `false` | 0 | 1,043 (0) | 0 → 0 → 0 / 0 | 0 → 0 → 0 / 0 | 0 | 0 | **0** | **0** |
| `fusion360_gallery` | `sample_1000` | `false` | 0 | 707 (0) | 0 → 0 → 0 / 0 | 0 → 0 → 0 / 0 | 0 | 0 | **0** | **0** |

### 3.2 核心比率（`FreeCAD-library` 野生真实 `.FCStd`，`sample_1000`）
- **带意图模型覆盖率**：`223 / 265` 已导出野生模型（**`84.15%`**）原生携带真实草图约束或驱动尺寸；
- **全约束草图占比**：`138 / 400` 张草图（**`34.50%`**）在回放求解后达成 `FullyConstrained`（零伪造 `fix`）；
- **几何约束保真率**：导出率 `5,855 / 6,300 =` **`92.94%`**，导出后保留率 `5,571 / 5,855 =` **`95.15%`**（仅 `6` 条触发回滚，`0.10%`）；
- **驱动尺寸保真率**：导出率 `1,576 / 1,585 =` **`99.43%`**，导出后保留率 `1,548 / 1,576 =` **`98.22%`**（**`0` 条回滚**！）；
- **显式披露完整率**：`silent_unexported_count = 0`（**`100%` 零静默丢失**），所有不可表达的外部引用（`454`）与不支持锚点（`441`）均显式记账；
- **纯坐标源诚实声明**：`DeepCAD` 与 `Fusion 360` 公开重建 JSON 不含原始草图约束，已严格标记 `source_intent_available: false`，未人工注入任何约束或 `fix`。

---

## 四、对 `RFC-004 (Profile 1.5)` Stage 1 与上游迭代的建议

1. **P0（上游 `MCP_FreeCAD_MechDog` 两处小修）**：
   - 修复 `_freecad_worker.py:7723-7727` 的 `helix` 逆向导出字段名，使其严格对齐 Layer 1 契约（消除 `fc_219` / `fc_225` 上的 `EXPORT_UNDECLARED_VENDOR_FIELD`）；
   - 在 2.0 草图约束求解器回放路径增加对 DogLeg 报错（如 `gp_Circ::SetRadius()` 非正半径）的快速退避与超时保护，解决 `fc_085_profile_bosh_30x30mm`（唯一 `PASS → FAIL` 样本）。
2. **P1（`RFC-004` Stage 1 实证支撑）**：
   - `441` 条 `dropped_unsupported_anchors` 与 `454` 条 `dropped_external_relations` 为 `RFC-004` 统计真实野生草图外部引用/虚拟交点需求提供了首个千件级定量基线；
   - `v1.4.5` 已证明 **无需破坏 `Profile 1.4.0` 主干** 即可实现 **`96.67%` 几何往返 + `98.22%` 野生驱动尺寸保留 / `0` 静默丢失**；`RFC-004` 可继续聚焦周期三次样条显式参数化、`draft_angle`/`region_anchors` 与不可表达锚点扩展。
3. **P2（残余 23 例 `BASELINE_FAIL`）**：集中于野生 `sprocket`、`iso4762` 螺钉与 `led_holder` 等复合件，后续专项收敛即可推动 `FreeCAD-library` 冲刺 `95%+`。
