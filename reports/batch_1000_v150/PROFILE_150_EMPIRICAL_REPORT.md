# `BENCH-M7` — `CrossCAD-IR v1.5.0`（`Profile 1.5.0`）千件野生实效复测报告

- **评估基线**：[`CrossCAD-IR v1.5.0`](https://github.com/wudahua/CrossCAD-IR/releases/tag/v1.5.0)（`d276d282`）+ [`MCP_FreeCAD_MechDog v0.7.0`](https://github.com/wudahua/MCP_FreeCAD_MechDog/releases/tag/v0.7.0)（`24106aff`）+ FreeCAD `1.1.1` / OCCT `7.8.1`
- **执行配置**：`sample_1000_seed20261231.json`，2 分片并发 + `--timeout 90`（端到端耗时 **`23m12s`**）；**严格维持 `core_strict`（`1e-4`）容差未放宽**。
- **保留历史基线（只读）**：[batch_1000_v142/SUMMARY.md](../batch_1000_v142/SUMMARY.md) · [batch_1000_v145/SUMMARY.md](../batch_1000_v145/SUMMARY.md) · [batch_1000_v146/SUMMARY.md](../batch_1000_v146/SUMMARY.md) · [batch_1000_v146_fc068/SUMMARY.md](../batch_1000_v146_fc068/SUMMARY.md) · [ISO 4762 重算审计](../batch_1000_v146_fc068/ISO4762_OCCT_RECOMPUTE_AUDIT.md)
- **本期汇总**：[SUMMARY.md](SUMMARY.md) · [summary.json](summary.json)

---

## 一、`M6.2 (v1.4.6 / v0.6.8) → M7 (v1.5.0 / v0.7.0)` 千件终榜对比

| 指标 | M6.2 (`v1.4.6 / v0.6.8`) | **M7 (`v1.5.0 / v0.7.0`)** | 变化 |
| --- | ---: | ---: | ---: |
| 并发配置与耗时 | 2 分片 / `90s` (`24m42s`) | **2 分片 / `90s` (`23m12s`)** | `-1m30s` |
| `S1_transpiled` → `S3_l2_compiled` (Clean) | `960/962` (`99.79%`) | **`960/962` (`99.79%`)** | `0` |
| **`S4` 严格主榜 (Raw)** | `940/1,000` (`94.00%`) | **`937/1,000` (`93.70%`)** | **`-3`** |
| **`S4` 严格主榜 (Clean)** | `940/962` (`97.71%`) | **`937/962` (`97.40%`)** | **`-3 (-0.31 pp)`** |
| `DeepCAD` (500) | `500/500` (`100.00%`) | **`500/500` (`100.00%`)** | `0`（零回归） |
| `Fusion 360` (Clean) | `193/195` (`98.97%`) | **`193/195` (`98.97%`)** | `0`（零回归） |
| **`FreeCAD-library` (Clean)** | `247/267` (`92.51%`) | **`244/267` (`91.39%`)** | **`-3 (-1.12 pp)`** |
| `circular_pattern` (节点在 PASS 中) | `8/11` | **`10/11`** | **`+2`** |
| `chamfer` (节点在 PASS 中) | `12/21` | **`1/21`** | **`-11`（见 §3）** |
| `OCCT_DEGENERATE_CURVE` | `1` | **`7`** | **`+6`（见 §3）** |
| `A_protocol_semantic` / `SKETCH_INTENT_UNEXPORTED` / `EXPORT_UNDECLARED_VENDOR_FIELD` / `INFRA` | `0 / 0 / 0 / 0` | **`0 / 0 / 0 / 0`** | 全零 ✅ |
| `B / C / D` | `2 / 20 / 38` | **`2 / 23 / 38`** | `C +3` |

### 1.1 逐件变化明细（`M6.2 → M7`）
- **新增通过（`+3` 件链轮，`circular_pattern: 8/11 → 10/11`）**：`fc_028_sprocket_iso606_simp`、`fc_155_sprocket_iso606_simp`、`fc_239_sprocket_iso606_simp`。
- **并发抖动（`-1` 件链轮）**：`fc_235_sprocket_iso606_simp` 在 2 分片负载下仅 `surface_area_rel=7.255e-02`（其余指标正常）；单件无竞争复测 **`PASS_CORE_STRICT`**（`volume_rel=4.94e-10`、`surface_area_rel=9.54e-10`、`bbox_abs_m=9.72e-14`、`cg_dist_m=2.00e-12`）。
- **新增回归（`-5` 件 `chamfer` 模型，`PASS → OCCT_DEGENERATE_CURVE`）**：`fc_049_iso4762_hex_socket_h`、`fc_086_iso4762_hex_socket_h`、`fc_109_feeder_pulley_9mm`、`fc_206_iso10642_hex_socket_`、`fc_251_iso4762_hex_socket_h`（另 `fc_209_zaxis_coupling_5x8mm` 由 `BASELINE_FAIL` 恶化为 `OCCT_DEGENERATE_CURVE`）。根因均已定位至上游 `v0.7.0` `_freecad_worker.py` `Face.normalAt` 二次取反 bug（详见 §3）。

---

## 二、`P0-3 virtual_sharp` 野生实效量化（`0 / 445`）

- **`virtual_sharp_refs` 发射总数**：**`0` 件模型 / `0` 条引用**。
- **`dropped_unsupported_anchors` 回收率**：`445 → 445`（跨 `181` 件 `FreeCAD-library` 模型，野生回收率 **`0.00%`**）。
- **2.0 草图意图保留率变化（`FreeCAD-library`）**：
  - `models_with_sketch_intent`: `225` | `sketches_total (FD)`: `409 (142 → 139)`
  - `constraints`（`Src → Exp → Ret / RB`）：`6,332 → 5,882 →` **`5,502 / 69`**（导出后保留率 `98.54% → 93.54%`，`-294` 条下降完全源于 6 件 `chamfer` 回归在 L3 编译阶段提前失败、未进入意图保留计数）
  - `dimensions`（`Src → Exp → Ret / RB`）：`1,598 → 1,588 →` **`1,501 / 2`**（导出后保留率 `99.62% → 94.52%`，`-81` 条同理）
  - `SKETCH_INTENT_UNEXPORTED`: **`0`** | `UNDECLARED_VENDOR_FIELD`: **`0`**

### 2.1 `445` 条未回收锚点的真实构成（Top 10 源件只读剖析）
对 `dropped_unsupported_anchors` 最高的 10 件源 `.FCStd`（`fc_029`、`fc_015`、`fc_068`、`fc_209`、`fc_273`、`fc_206`、`fc_013`、`fc_049`、`fc_051`、`fc_094`）直接解析 `Sketcher::SketchObject.Constraints`，负 `geo_id` 约束分布如下：

| 约束类型 | 目标引用 | Top 10 合计次数 |
| --- | --- | ---: |
| `Symmetric` | 草图主轴 `axis(-2,0)` / `axis(-1,0)` | **`26`** (`15 + 11`) |
| `PointOnObject` | 草图主轴 `axis(-1,0)` / `axis(-2,0)` | **`22`** (`13 + 9`) |
| `PointOnObject` / `DistanceX` / `DistanceY` | 外部投影几何 `ext_geo (geo_id <= -3)` | `11` (`8 + 1 + 2`) |
| `Angle` / `Distance` | 草图主轴 `axis(-1/-2)` | `3` (`1 + 1 + 1`) |

- **结论**：野生 `FreeCAD-library` 中 `445` 条 `dropped_unsupported_anchors` 的压倒性主因是**草图 X/Y 主轴引用（`geo_id in (-1, -2)`）**（`Symmetric` 关于 X/Y 轴、`PointOnObject` 落在 X/Y 轴上），**而非**同草图双 `PointOnObject` 构造点（`virtual_sharp`）。后续若要实质性回收这批野生约束，建议在下一代 Profile（如 `1.6`）引入显式 **`@x_axis` / `@y_axis`** 草图主轴锚点。

---

## 三、`P0-4 edgeAnchor.full_loop + adjacent_normals` 实效与上游 `v0.7.0` 回归定位

- **自动升版 `crosscad-ir/1.5` 模型数**：**`16` 件**（`6` 件 `S4 PASS`，`10` 件失败：`7` 件 `OCCT_DEGENERATE_CURVE` + `3` 件 `BASELINE_FAIL`）。
- **特性发射量**：`edgeAnchor.full_loop` 共 **`9` 件 / `21` 条**；`edgeAnchor.adjacent_normals` 共 **`16` 件 / `49` 条**。
- **定点复核对象**：
  - `fc_094_sk08`：发射 `full_loop=4, adjacent_normals=4`，编译通过但仍 `BASELINE_FAIL`（`volume_rel=2.640e-02`, `surface_area_rel=9.004e-02`, `cg_dist_m=1.174e-04`）。
  - `fc_225_screw_tornillo_screw`：发射 `full_loop=1, adjacent_normals=4`，仍 `OCCT_DEGENERATE_CURVE`（`best_dist=inf`，边 `near=[-0.0027, 3.31e-19, 0.0122]`）。

### 3.1 7 例 `P0-4` 边锚点失配明细（`chamfer: 12/21 → 1/21`）

| `item_id` | M6.2 (`v0.6.8`) | M7 (`v0.7.0`) | `full_loop` / `adj_normals` | 实测 `best_dist` |
| --- | :---: | :---: | :---: | ---: |
| `fc_049_iso4762_hex_socket_h` | `PASS` | **`FAIL` (回归)** | `3 / 3` | `28.0000 mm` |
| `fc_086_iso4762_hex_socket_h` | `PASS` | **`FAIL` (回归)** | `3 / 3` | `18.0004 mm` |
| `fc_109_feeder_pulley_9mm` | `PASS` | **`FAIL` (回归)** | `2 / 2` | `inf` |
| `fc_206_iso10642_hex_socket_` | `PASS` | **`FAIL` (回归)** | `2 / 2` | `inf` |
| `fc_251_iso4762_hex_socket_h` | `PASS` | **`FAIL` (回归)** | `3 / 4` | `4.0000 mm` |
| `fc_209_zaxis_coupling_5x8mm` | `BASELINE_FAIL (0.11%)` | **`OCCT_DEGENERATE_CURVE` (恶化)** | `0 / 6` | `11.4000 mm` |
| `fc_225_screw_tornillo_screw` | `OCCT_DEGENERATE_CURVE` | `OCCT_DEGENERATE_CURVE` | `1 / 4` | `inf` |

### 3.2 根因实证：`Part.Face.normalAt(u, v)` 二次取反
在 FreeCAD `1.1.1` / OCCT `7.8.1` 上对标准 `Part.makeBox(10, 10, 10)` 实测：
- `x=0`（`Orientation="Reversed"`）→ `normalAt` 已返回 **`[-1.0, 0.0, 0.0]`**（外法向）；
- `y=0`（`Orientation="Reversed"`）→ `normalAt` 已返回 **`[0.0, -1.0, 0.0]`**（外法向）；
- `z=0`（`Orientation="Reversed"`）→ `normalAt` 已返回 **`[0.0, 0.0, -1.0]`**（外法向）。

`MCP_FreeCAD_MechDog v0.7.0` 的 `_freecad_worker.py` 在**导出侧**（`adjacent_normals` 计算）和**导入侧**（`_edge_adjacent_outward_normals`）均误加了：
```python
if getattr(f, "Orientation", "Forward") == "Reversed":
    n = App.Vector(-n.x, -n.y, -n.z)
```
这会把 `Reversed` 面的外法向**二次取反成内法向**。当源件与重建实体对应面的 `Orientation` 相反（如 `fc_049` 螺杆端面、`fc_109` 皮带轮 `PartDesign::Chamfer` 底面）时，`_match_edges` 的 `adjacent_normals` 硬过滤（`dot >= 0.92`）会错拒真边——`fc_049` 跳过 `z=-25 mm` 的底边而错配至 `z=+3 mm` 的头顶面（相距正好 `28.0000 mm`），`fc_109` / `fc_206` / `fc_225` 则全部被过滤至 `best_dist=inf`。

> **上游修复建议（`MCP_FreeCAD_MechDog v0.7.1`）**：移除导出侧与导入侧对 `f.normalAt(u, v)` 的 `Orientation == "Reversed"` 二次取反（并在 `v0.7.1` 修复后复跑 `BENCH-M7.1`）。

---

## 四、`P0-1a / P0-1b / P0-2` 野生触发与残余 25 件非 PASS 明细

- **`P0-1a`（外倾拔模/反转切除）**：野生触发 **`0` 例**。
- **`P0-1b`（双侧拉伸 / 双向薄壁）**：野生触发 **`0` 例**。
- **`P0-2`（二维 `region_anchors`）**：野生触发 **`0` 例**。
- **`P1-3`（`base_brep` 混合体）**：野生触发 **`0` 例**。

| 聚类 | 数量 | 样本明细 |
| --- | ---: | --- |
| **8 例 ISO 4762 螺钉（M6.2 已审计）** | `8` | `fc_016`, `fc_045`, `fc_135`, `fc_150`, `fc_221`, `fc_260`, `fc_263`, `fc_266`（OCCT `7.8.1` 原位重算 `rel ≤ 2.28e-12`） |
| **7 例 `P0-4` `chamfer` `adjacent_normals` 失配** | `7` | `fc_049`, `fc_086`, `fc_109`, `fc_206`, `fc_209`, `fc_225`, `fc_251`（见 §3） |
| **5 例复合多特征 `BASELINE_FAIL`** | `5` | `fc_015_led_holder`, `fc_094_sk08`, `fc_142_t_type_square_nut`, `fc_246_nyloc-nut_m3`, `fc_273_lm8uu` |
| **1 例链轮并发面积抖动** | `1` | `fc_235_sprocket_iso606_simp`（单件复测 `PASS_CORE_STRICT`，`vol_rel=4.94e-10`） |
| **2 例 `Fusion 360` 源退化** | `2` | `f360_107573_b6e2ab64_0001`, `f360_133564_b5340c41_0004`（`RuntimeError: Bnd_Box is void`） |
| **2 例 scripted 自定义对象 (`B`)** | `2` | `fc_054_led_holder_plug`, `fc_186_gt2pulley`（`Part::FeaturePython`，`GAP_UNSUPPORTED_FEATURE_TREE`） |

> 若 `MCP_FreeCAD_MechDog v0.7.1` 移除 `Face.normalAt` 二次取反并消除上述 5 件回归，预期严格主榜可回升至 **`942–943/962`（`97.92%–98.02%`）**（叠加 8 例 ISO 4762 重算参考口径达 **`950–951/962` = `98.75%–98.86%`**）。
