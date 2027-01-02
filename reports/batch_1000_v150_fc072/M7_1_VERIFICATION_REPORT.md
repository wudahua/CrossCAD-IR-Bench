# `BENCH-M7.1` — `CrossCAD-IR v1.5.0` + `MCP_FreeCAD_MechDog v0.7.2` 千件验收复测报告

- **评估基线**：[`CrossCAD-IR v1.5.0`](https://github.com/wudahua/CrossCAD-IR/releases/tag/v1.5.0)（`d276d282`）+ [`MCP_FreeCAD_MechDog v0.7.2`](https://github.com/wudahua/MCP_FreeCAD_MechDog/releases/tag/v0.7.2)（`0cee0dba`）+ FreeCAD `1.1.1` / OCCT `7.8.1`
- **执行配置**：`sample_1000_seed20261231.json`，2 分片并发 + `--timeout 90`（端到端耗时 **`20m41s`**）；**严格维持 `core_strict`（`1e-4`）容差未放宽**。
- **保留历史基线（只读）**：[batch_1000_v142/SUMMARY.md](../batch_1000_v142/SUMMARY.md) · [batch_1000_v145/SUMMARY.md](../batch_1000_v145/SUMMARY.md) · [batch_1000_v146/SUMMARY.md](../batch_1000_v146/SUMMARY.md) · [batch_1000_v146_fc068/SUMMARY.md](../batch_1000_v146_fc068/SUMMARY.md) · [batch_1000_v150/PROFILE_150_EMPIRICAL_REPORT.md](../batch_1000_v150/PROFILE_150_EMPIRICAL_REPORT.md)
- **本期汇总**：[SUMMARY.md](SUMMARY.md) · [summary.json](summary.json)

---

## 一、三版本千件对比（`M6.2 → M7 → M7.1`）

| 指标 | M6.2 (`v1.4.6 / v0.6.8`) | M7 (`v1.5.0 / v0.7.0`) | **M7.1 (`v1.5.0 / v0.7.2`)** |
| --- | ---: | ---: | ---: |
| 并发配置与耗时 | 2 分片 / `90s` (`24m42s`) | 2 分片 / `90s` (`23m12s`) | **2 分片 / `90s` (`20m41s`)** |
| `S1_transpiled` → `S3_l2_compiled` (Clean) | `960/962` (`99.79%`) | `960/962` (`99.79%`) | **`960/962` (`99.79%`)** |
| **`S4` 严格主榜 (Raw)** | `940/1,000` (`94.00%`) | `937/1,000` (`93.70%`) | **`939/1,000` (`93.90%`)** |
| **`S4` 严格主榜 (Clean)** | `940/962` (`97.71%`) | `937/962` (`97.40%`) | **`939/962` (`97.61%`)** |
| `DeepCAD` (500) | `500/500` (`100.00%`) | `500/500` (`100.00%`) | **`500/500` (`100.00%`)** |
| `Fusion 360` (Clean) | `193/195` (`98.97%`) | `193/195` (`98.97%`) | **`193/195` (`98.97%`)** |
| **`FreeCAD-library` (Clean)** | `247/267` (`92.51%`) | `244/267` (`91.39%`) | **`246/267` (`92.13%`)** |
| **`chamfer` (节点在 PASS 中)** | `12/21` | `1/21` *(回归)* | **`12/21`（100% 恢复）** |
| `circular_pattern` (节点在 PASS 中) | `8/11` | `10/11` | **`7/11`（见 §4 抖动说明）** |
| `combine` 节点总数 | `24` | `24` | **`23`（消除 `fc_225` 冗余 union）** |
| **`OCCT_DEGENERATE_CURVE`** | `1` | `7` | **`0`（全部清零 ✅）** |
| `crosscad-ir/1.5` (`S4` 通过) | — | `6/16` | **`11/16`（`+5` ✅）** |
| 2.0 草图约束保留（`Exp=5,882`） | `5,796 / 73 RB` (`98.54%`) | `5,502 / 69 RB` (`93.54%`) | **`5,819 / 63 RB`（`98.93%` 新高）** |
| 2.0 驱动尺寸保留（`Exp=1,588`） | `1,582 / 2 RB` (`99.62%`) | `1,501 / 2 RB` (`94.52%`) | **`1,586 / 2 RB`（`99.87%` 新高）** |
| 全约束草图数（`409` 张） | `142` | `139` | **`144`（新高）** |
| `A / SKETCH_INTENT_UNEXPORTED / UNDECLARED_VENDOR_FIELD / INFRA` | `0 / 0 / 0 / 0` | `0 / 0 / 0 / 0` | **`0 / 0 / 0 / 0`（全零 ✅）** |
| `B / C / D` | `2 / 20 / 38` | `2 / 23 / 38` | **`2 / 21 / 38`** |

---

## 二、7 件 `P0-4` 回归样件闭环验证（`7/7` 编译通过、`best_dist=inf = 0`）

| `item_id` | M7 (`v0.7.0`) | **M7.1 (`v0.7.2`)** | 定点/实测精度指标 |
| --- | :---: | :---: | --- |
| `fc_049_iso4762_hex_socket_h` | `OCCT_DEGENERATE_CURVE` (`28.0 mm`) | **`PASS_CORE_STRICT` ✅** | `vol_rel=1.39e-11` · `area_rel=1.81e-11` |
| `fc_086_iso4762_hex_socket_h` | `OCCT_DEGENERATE_CURVE` (`18.0 mm`) | **`PASS_CORE_STRICT` ✅** | `vol_rel=1.04e-11` · `area_rel=4.40e-11` |
| `fc_109_feeder_pulley_9mm` | `OCCT_DEGENERATE_CURVE` (`inf`) | **`PASS_CORE_STRICT` ✅** | `vol_rel=5.47e-06` · `area_rel=9.18e-06` |
| `fc_206_iso10642_hex_socket_` | `OCCT_DEGENERATE_CURVE` (`inf`) | **`PASS_CORE_STRICT` ✅** | `vol_rel=1.26e-11` · `area_rel=6.44e-12` |
| `fc_251_iso4762_hex_socket_h` | `OCCT_DEGENERATE_CURVE` (`4.0 mm`) | **`PASS_CORE_STRICT` ✅** | `vol_rel=8.65e-12` · `area_rel=7.57e-12` |
| `fc_209_zaxis_coupling_5x8mm` | `OCCT_DEGENERATE_CURVE` (`11.4 mm`) | **编译通过**（既知 `BASELINE_FAIL`） | `vol_rel=1.15e-03` · `area_rel=2.44e-01` |
| `fc_225_screw_tornillo_screw` | `OCCT_DEGENERATE_CURVE` (`inf`) | **编译通过**（`BASELINE_FAIL`） | OCCT `7.8.1`: `vol_rel=5.85e-01` · `area_rel=5.69e-01` *(上游 FreeCAD `26.3` 测得 `1.12%`)* |

- **`v0.7.2` 两大修复均已实证生效**：
  1. 移除 `Part.Face.normalAt(u, v)` 在 `Reversed` 面的二次取反并按 `near` 最近投影点采样后，`chamfer` 由 `1/21` 100% 恢复至 `12/21`，`OCCT_DEGENERATE_CURVE` 与 `best_dist=inf` 全部清零；
  2. `fc_225` 补齐 `Body.Tip` 外部引用消费后，全集 `combine` 节点数从 `24 → 23`，`fc_225` 顺利通过编译阶段（残余螺旋扫掠体积差在 OCCT `7.8.1` 上为 `58.51%`，在 FreeCAD `26.3` 上为 `1.12%`，属 OCCT 内核版本间的螺旋扫掠差异）。

---

## 三、`Profile 1.5.0` 采用度汇总

- **`crosscad-ir/1.5` schema**：`16` 件（**`11` 件 `S4 PASS`**，较 M7 `+5`）。
- **`P0-4`**：`edgeAnchor.full_loop` `9` 件 / `21` 条；`edgeAnchor.adjacent_normals` `16` 件 / `49` 条。
- **`P0-3` `virtual_sharp`**：`0` 件 / `0` 条（`dropped_unsupported_anchors` 仍为 `445` 条，已记入 `CrossCAD-IR` **`RFC-005`** 高优先级候选 `@x_axis` / `@y_axis`）。
- **`P0-1a / P0-1b / P0-2 / P1-3`**：野生触发 `0` 例。

---

## 四、残余 23 件非 PASS 样本明细（`2 B` + `21 C`）

| 聚类 | 数量 | 样本与客观说明 |
| --- | ---: | --- |
| **8 例 ISO 4762 螺钉（M6.2 已审计）** | `8` | `fc_016`, `fc_045`, `fc_135`, `fc_150`, `fc_221`, `fc_260`, `fc_263`, `fc_266`（OCCT `7.8.1` 原位重算 `rel ≤ 2.28e-12`） |
| **4 例多齿链轮 `surface_area_rel` 非确定性抖动** | `4` | `fc_028` (`6.89%`，单件 **`PASS_CORE_STRICT` `2.70e-10`**)、`fc_155` (`23.22%`，M7 通过 / M6.2 单件 `5.05e-10`)、`fc_235` (`7.26%`，M7 单件 `9.54e-10` / 本轮单件 `vol_rel=3.85e-7, area_rel=7.26%`)、`fc_252` (`4.74%`，单件 **`PASS_CORE_STRICT` `5.61e-10`**) — **体积/包围盒/质心全过**，系 OCCT `7.8.1` `_binary_tree_fuse` 多齿共面面积非确定性抖动 |
| **7 例复合多特征 `BASELINE_FAIL`** | `7` | `fc_015_led_holder`, `fc_094_sk08`, `fc_142_t_type_square_nut`, `fc_209_zaxis_coupling_5x8mm`, `fc_225_screw_tornillo_screw`, `fc_246_nyloc-nut_m3`, `fc_273_lm8uu` |
| **2 例 `Fusion 360` 源退化** | `2` | `f360_107573_b6e2ab64_0001`, `f360_133564_b5340c41_0004`（`RuntimeError: Bnd_Box is void`） |
| **2 例 scripted 自定义对象 (`B`)** | `2` | `fc_054_led_holder_plug`, `fc_186_gt2pulley`（`Part::FeaturePython`，`GAP_UNSUPPORTED_FEATURE_TREE`） |

> **口径说明**：严格主榜维持 `core_strict 1e-4` 不放宽，如实记录 **`939/962 = 97.61%`**（Raw `939/1,000 = 93.90%`）；若仅作诊断参考剔除上述 4 例链轮 OCCT `7.8.1` 面积非确定性抖动（`+4`）与 8 例已审计 ISO 4762 历史微锥面重算差异（`+8`），几何实体等效通过率达 **`951/962 = 98.86%`**。
