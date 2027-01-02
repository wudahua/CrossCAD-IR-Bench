# CrossCAD-IR-Bench

[![ci-smoke](https://github.com/wudahua/CrossCAD-IR-Bench/actions/workflows/ci-smoke.yml/badge.svg)](https://github.com/wudahua/CrossCAD-IR-Bench/actions/workflows/ci-smoke.yml) ![license](https://img.shields.io/badge/license-MIT-green) ![python](https://img.shields.io/badge/python-3.10%2B-blue) ![CrossCAD-IR](https://img.shields.io/badge/CrossCAD--IR-v1.5.0-blue) ![MCP_FreeCAD_MechDog](https://img.shields.io/badge/FreeCAD--MCP-v0.7.2-orange) ![1000-model](https://img.shields.io/badge/1%2C000--model%20clean%20S4-97.61%25-brightgreen)

当前已完成 **Phase 9 / `BENCH-M7.1` 验收复测**：基于 [`CrossCAD-IR v1.5.0`](https://github.com/wudahua/CrossCAD-IR/releases/tag/v1.5.0)（`d276d282`）与 [`MCP_FreeCAD_MechDog v0.7.2`](https://github.com/wudahua/MCP_FreeCAD_MechDog/releases/tag/v0.7.2)（`0cee0dba`）+ FreeCAD `1.1.1` / OCCT `7.8.1`，完成 **`1,000` 件**分层抽样复跑（`seed = 20261231`，2 分片 `--timeout 90`，`20m41s`）：严格主榜 **`939/962 = 97.61%`**（`DeepCAD 500/500 = 100%`、`Fusion 360 193/195 = 98.97%`、`FreeCAD-library 246/267 = 92.13%`），**`v0.7.0` 回归 7/7 全部闭环**（`chamfer 1/21 → 12/21`、`OCCT_DEGENERATE_CURVE 7 → 0`、`best_dist=inf = 0`、`crosscad-ir/1.5` 通过 `6/16 → 11/16`），**2.0 草图设计意图保留率创历史新高**（约束 **`5,819/5,882 = 98.93%`**、尺寸 **`1,586/1,588 = 99.87%`**、`144` 全约束草图），全局 **`A=0`**、**`SKETCH_INTENT_UNEXPORTED=0`**、**`EXPORT_UNDECLARED_VENDOR_FIELD=0`**、**`INFRA=0`**。[M7.1 千件终榜](reports/batch_1000_v150_fc072/SUMMARY.md) · [M7.1 验收报告](reports/batch_1000_v150_fc072/M7_1_VERIFICATION_REPORT.md) · [M7 实证报告](reports/batch_1000_v150/PROFILE_150_EMPIRICAL_REPORT.md) · [M6.2 历史千件](reports/batch_1000_v146_fc068/SUMMARY.md) · [ISO 4762 重算审计](reports/batch_1000_v146_fc068/ISO4762_OCCT_RECOMPUTE_AUDIT.md) · [S12 三核裁判](reports/s12_occt_referee_v142.md) · [20 件烟测](reports/latest_smoke_20.md) · [数据集许可](DATASET_LICENSES.md)

> 用 1,000 份真实开源参数化模型给 [`CrossCAD-IR`](https://github.com/wudahua/CrossCAD-IR) 做「无头全量体检」，并用第三方 **OCCT** 给四核互通结果做「中立几何裁决」——**零外部 CAD 模型入库**，每项结论都可复现、可审计。

**CrossCAD-IR-Bench** 是由 **[机械狗社区](https://mechdog.cn/about.html)** 发起并开源的独立压测与中立几何裁判仓（MIT）。它与 [`CrossCAD-IR`](https://github.com/wudahua/CrossCAD-IR) 契约主仓及四个 CAD 建模 MCP 仓协同，专门负责 Phase 7 长尾覆盖率基准与 Phase 6.5 跨内核几何偏差归因。

- **适合**：批量验证 `CrossCAD-IR` 在野生开源数据集上的往返转化率、自动化定位协议缺口（`A`）/ 导出器边界（`B`）/ 内核容差（`C`）/ 源数据脏项（`D`）、在无 GUI 环境下用 OCCT 执行双向距离场与 G0/G1/G2 连续性对拍。
- **不适合**：在本仓直接下载或查找外部 `.FCStd` / `.step` / `.7z` 模型文件，或在本仓查找各家商业 CAD 的 COM/Toolkit 源码——本仓**仅分发代码、抽样清单、20 件 MIT 内置烟测夹具与聚合统计报告**。

---

## 架构总览

![CrossCAD-IR-Bench 无头千件压测与中立 OCCT 几何裁判架构](docs/assets/crosscad-ir-bench-architecture.svg)

---

## 核心亮点

- **零外部模型入库**：外部数据集（DeepCAD、FreeCAD-library、Fusion 360 Gallery）仅在运行时流式拉取至 `.cache/datasets/`（git-ignored）并做 SHA-256 校验，仓库体积严格控制在 `< 5 MB`（当前 `< 1 MB`）。
- **四段隔离无头压测漏斗**：Host 层严禁直接导入 `FreeCAD` / `Part` / `PartDesign` / `Sketcher`，全部 OCCT 与 FreeCAD 编译操作运行在隔离子进程中，稳定走通 `S1` 转译/导出 → `S2` L0 校验 → `S3` L2 编译 → `S4` 无头 L3 `final_reload` 与基线对拍。
- **第三方中立 OCCT 几何裁判**：内置 `occt-referee` 子命令，通过 `BRepExtrema_DistShapeShape` 计算双向 P95 / max 对称距离偏差并支持开放片体 G0 / G1 / G2 接缝采样，已用于 `S12` 三核（CGM / Parasolid / OCCT）归因对拍。
- **四桶根因分诊与子原因聚类**：严格区分 `A_protocol_semantic`、`B_transpiler_or_exporter`、`C_adapter_or_kernel`、`D_dirty_source_data` 与 `INFRA_FETCH_ERROR`（抓取限流绝不误标为协议缺口），并输出 `b_transpiler_subreasons`、`c_adapter_subreasons` 与 `L0_EXPORT_INVALID:*` 细项。
- **字节级零漂移确定性报告**：生成的 `SUMMARY.md`、`summary.json`、`node_coverage.json`、`triage_A_candidates.json` 零时间戳、零绝对本地路径、键序严格固定，CI 直接做字节级 `diff` 校验。

---

## 实测成绩总览

### 1. 千件分层压测终榜（`sample_1000_seed20261231`）

| 指标 | M6.2 (`v1.4.6 / v0.6.8`) | M7 (`v1.5.0 / v0.7.0`) | **M7.1 (`v1.5.0 / v0.7.2`)** |
| --- | ---: | ---: | ---: |
| 并发配置与耗时 | 2 分片 / `90s` (`24m42s`) | 2 分片 / `90s` (`23m12s`) | **2 分片 / `90s` (`20m41s`)** |
| `S1_transpiled`（→`S3` 合法编译） | 960/962 (99.79% clean) | 960/962 (99.79% clean) | **960/962 (99.79% clean)** |
| **`S4_l3_reloaded_match` (Raw)** | 940/1,000 (94.00%) | 937/1,000 (93.70%) | **939/1,000 (93.90%)** |
| **`S4_l3_reloaded_match` (Clean)** | 940/962 (97.71%) *(重算参考 `98.54%`)* | 937/962 (97.40%) *(含 5 件 `P0-4` 回归)* | **939/962 (97.61%)** *(含 4 链轮抖动)* |
| **`DeepCAD` (500)** | 500/500 (100.00%) | 500/500 (100.00%) | **500/500 (100.00%)** |
| **`Fusion 360 Gallery` (200, CC-BY-NC-4.0)** | 193/195 (98.97% clean) | 193/195 (98.97% clean) | **193/195 (98.97% clean)** |
| **`FreeCAD-library` (300 @ `398e284626`)** | 247/267 (92.51% clean) | 244/267 (91.39% clean) | **246/267 (92.13% clean)** |
| `chamfer` / `OCCT_DEGENERATE_CURVE` | `12/21` / `1` | `1/21` / `7` | **`12/21` / `0` ✅** |
| `A_protocol_semantic` / `SKETCH_INTENT_UNEXPORTED` / `UNDECLARED_VENDOR_FIELD` | `0 / 0 / 0` | `0 / 0 / 0` | **`0 / 0 / 0`** |
| `B / C / D / INFRA` | `2 / 20 / 38 / 0` | `2 / 23 / 38 / 0` | **`2 / 21 / 38 / 0`** |

> **2.0 草图设计意图新高（`FreeCAD-library` `sample_1000`）**：`225` 件带意图模型 / `409` 张草图（**`144`** 全约束），约束 **`6,332 → 5,882 → 5,819 / 63 RB`（导出后保留 `98.93%`）**，驱动尺寸 **`1,598 → 1,588 → 1,586 / 2 RB`（导出后保留 `99.87%`）**，`Drop Ext=460`、`Drop Unsup=445`（`virtual_sharp=0`，已纳入 `RFC-005` `@x_axis/@y_axis` 候选），`SKETCH_INTENT_UNEXPORTED=0`、`UNDECLARED_VENDOR_FIELD=0`。明细见 [reports/batch_1000_v150_fc072/SUMMARY.md](reports/batch_1000_v150_fc072/SUMMARY.md) 与 [M7_1_VERIFICATION_REPORT.md](reports/batch_1000_v150_fc072/M7_1_VERIFICATION_REPORT.md)。

### 2. 300 件固定基准五阶段演进（`M2 → M6`）

| 基准 | M2 (`97ade746`) | M3 (`v0.4.0`) | M4 (`v0.4.2`) | M5 (`v1.4.2 / v0.5.1`) | **M6 (`v1.4.5 / v0.6.4`)** |
| --- | ---: | ---: | ---: | ---: | ---: |
| `sample_300` Clean `S4` | 144/289 (49.83%) | 172/287 (59.93%) | 215/287 (74.91%) | 277/287 (96.52%) | **277/287 (96.52%)** |
| `FreeCAD-library` (90) | 0/79 (0.00%) | 0/79 (0.00%) | 10/79 (12.66%) | 72/79 (91.14%) | **72/79 (91.14%)** |
| `DeepCAD` (150) / `Fusion` (60) | 112 / 32 | 134 / 38 | 150 / 55 | 150/150 / 55/58 | **150/150 / 55/58** |

明细见 [reports/batch_300_v145/SUMMARY.md](reports/batch_300_v145/SUMMARY.md)（历史只读：[reports/batch_300_v142/SUMMARY.md](reports/batch_300_v142/SUMMARY.md)）。

### 3. `S12` 三核中立裁判与 `20` 件内置烟测

- **`20` 件 MIT 合成烟测（`v1.4.5 / v0.6.4`）**：[reports/latest_smoke_20.md](reports/latest_smoke_20.md) — `S1`–`S4` **`20/20`** 全绿 + OCCT 双向偏差 `< 0.01 mm`（含 `Sketch Design Intent Coverage (2.0)` 表，字节级零漂移）。
- **`S12` 三核 OCCT 几何对拍**：[reports/s12_occt_referee_v142.md](reports/s12_occt_referee_v142.md) — CATIA CGM vs SW Parasolid vs FreeCAD OCCT：`no_window` 与 `circular_window` 差异 `< 0.02 mm³`；唯独 6 点闭合周期三次样条出现内核参数化分化（`16,855.92 < 16,868.18 < 16,873.11 mm³`），已沉淀为 MIT 洁净室候选 [`cand_01_periodic_cubic_spline.json`](manifests/rfc004_candidates/cand_01_periodic_cubic_spline.json)。

---

## 三条治理红线（MIT Clean-Room）

1. **零外部模型入库**：严禁向 Git 提交任何 `*.FCStd`、`*.step`、`*.stp`、`*.brep`、`*.7z`、`*.tar.gz` 文件。所有外部数据集仅在运行时拉取至 `.cache/datasets/`（git-ignored）并校验 SHA-256，详见 [DATASET_LICENSES.md](DATASET_LICENSES.md)。
2. **MIT Clean-Room 隔离**：确认的 `A_protocol_semantic` 协议缺口必须提炼为**全新独立尺寸的 MIT 合成最小复现夹具**，严禁将外部模型坐标或派生文件回传至 `wudahua/CrossCAD-IR`。
3. **零 AGPL-3.0 源码迁移**：仅依赖 MIT 许可组件（`crosscad-ir`、`MCP_FreeCAD_MechDog`），严禁从 `MCP_Solidworks_Mechdog`（AGPL-3.0）拷贝源码。

---

## 快速开始

### 环境要求与运行

- **环境要求**：Python `3.12+`、`uv`、本地可执行的 `FreeCADCmd`（可选：无 FreeCAD 环境也可运行离线单测）。

```bash
uv sync --python 3.12 --extra freecad --extra dev

# 指向本机 FreeCADCmd（JSON argv 数组）
# PowerShell: $env:FREECAD_TEST_COMMAND = '["D:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe"]'
# Bash:       export FREECAD_TEST_COMMAND='["/usr/bin/freecadcmd"]'

# 运行全量单测与 20 件 MIT 合成烟测
uv run pytest -q

# 运行 20 件无头漏斗 + OCCT 中立裁判 + 确定性报告
uv run crosscad-bench run-headless \
  --manifest manifests/smoke_20_synthetic_mit.json \
  --out /tmp/smoke_20.jsonl \
  --with-referee

uv run crosscad-bench report \
  --input /tmp/smoke_20.jsonl \
  --out-md reports/latest_smoke_20.md
```

### CLI 子命令一览

| 子命令 | 职责说明 |
| --- | --- |
| `crosscad-bench fetch` | 按清单拉取外部样本至 `.cache/datasets/`，做 SHA-256 与文件头校验（内置 `FETCH_RATE_LIMITED` 保护） |
| `crosscad-bench transpile` | 将 DeepCAD / Fusion 360 JSON（或 `.FCStd` 逆向探针）转译为 `crosscad-ir/1.4` |
| `crosscad-bench run-headless` | 执行隔离四段漏斗（`S1`–`S4` + 可选分片 `--shard-index` / `--shard-total` + 可选 `--with-referee`） |
| `crosscad-bench occt-referee` | 调用无头 OCCT 对比两个 STEP / BREP / FCStd 形状（双向 P95/max + 可选 G0/G1/G2 接缝采样） |
| `crosscad-bench triage` | 执行四桶根因分诊（`A` / `B` / `C` / `D` / `INFRA_FETCH_ERROR`） |
| `crosscad-bench report` | 生成字节级零漂移的 `SUMMARY.md`、`summary.json`、`node_coverage.json`、`triage_A_candidates.json` |

---

## 文档与报告导航

| 我想… | 查看文档 |
| --- | --- |
| 查看 `M7.1`（`v1.5.0 / v0.7.2`）千件验收终榜与 `P0-4` 闭环报告 | [reports/batch_1000_v150_fc072/SUMMARY.md](reports/batch_1000_v150_fc072/SUMMARY.md)、[M7_1_VERIFICATION_REPORT.md](reports/batch_1000_v150_fc072/M7_1_VERIFICATION_REPORT.md) |
| 查看 `M7`（`v1.5.0 / v0.7.0`）千件终榜与 `Profile 1.5.0` 野生实证报告 | [reports/batch_1000_v150/SUMMARY.md](reports/batch_1000_v150/SUMMARY.md)、[PROFILE_150_EMPIRICAL_REPORT.md](reports/batch_1000_v150/PROFILE_150_EMPIRICAL_REPORT.md) |
| 查看 `M6.2`（`v1.4.6 / v0.6.8`）千件终榜与 8 例螺钉 OCCT 重算审计 | [reports/batch_1000_v146_fc068/SUMMARY.md](reports/batch_1000_v146_fc068/SUMMARY.md)、[ISO4762_OCCT_RECOMPUTE_AUDIT.md](reports/batch_1000_v146_fc068/ISO4762_OCCT_RECOMPUTE_AUDIT.md) |
| 查看 `M6.1`（`v1.4.6 / v0.6.6`）千件终榜与 `RFC-004` 收益估算 | [reports/batch_1000_v146/SUMMARY.md](reports/batch_1000_v146/SUMMARY.md)、[reports/rfc004_empirical_assessment_v146.md](reports/rfc004_empirical_assessment_v146.md) |
| 查看 `v1.4.5` 历史只读千件终榜与评估报告 | [reports/batch_1000_v145/SUMMARY.md](reports/batch_1000_v145/SUMMARY.md)、[reports/rfc004_empirical_assessment_v145.md](reports/rfc004_empirical_assessment_v145.md) |
| 查看 `S12` 三核（CGM / Parasolid / OCCT）几何对拍报告 | [reports/s12_occt_referee_v142.md](reports/s12_occt_referee_v142.md) |
| 查看 `v1.4.5` 300 件固定基准 / 20 件烟测报告 | [reports/batch_300_v145/SUMMARY.md](reports/batch_300_v145/SUMMARY.md)、[reports/latest_smoke_20.md](reports/latest_smoke_20.md) |
| 查看 `v1.4.2` 历史只读千件终榜与评估报告 | [reports/batch_1000_v142/SUMMARY.md](reports/batch_1000_v142/SUMMARY.md)、[reports/rfc004_empirical_assessment_v142.md](reports/rfc004_empirical_assessment_v142.md) |
| 查看 `RFC-004` MIT 洁净室最小复现候选夹具 | [manifests/rfc004_candidates/README.md](manifests/rfc004_candidates/README.md) |
| 了解外部数据集来源、许可限制与引用规范 | [DATASET_LICENSES.md](DATASET_LICENSES.md) |
| 阅读开发红线、本地校验与跨仓异步协同约定 | [AGENTS.md](AGENTS.md) |

---

## 里程碑演进

- **M1（已完成）**：完成独立压测仓骨架、三条红线、三级拉取器、转译器、隔离 L3 运行器、OCCT 裁判、分诊报告引擎、20 件 MIT 合成烟测与 CI 工作流。
- **M2（已完成）**：建立 300 件分层抽样清单（`DeepCAD 150` / `FreeCAD-library 90` / `Fusion 60`）、流式归档防爆盘拉取与 `S12` 三核 OCCT 归因报告。
- **M3（已完成）**：升至 `MCP_FreeCAD_MechDog v0.4.0`，消除 `multi_region_subloop` 假阳性，新增 `C_adapter_or_kernel` 子原因聚类，完成首轮千件全量跑批。
- **M4（已完成）**：升至 `v0.4.2`，接入 `GAP_BREP_ONLY_NO_FEATURE_TREE` / `GAP_UNSUPPORTED_FEATURE_TREE` 诊断，达 `733/1,000`（`DeepCAD 500/500`、`Fusion 193/195`、`FreeCAD-library 40/266`），发布 `RFC-004` 评估报告与 MIT 候选夹具。
- **M5（已完成 · Phase 7.5 结项）**：修复 `_PROBE_SCRIPT` 仅计根实体体积并新增 `b_transpiler_subreasons` 可观测性，定位并驱动上游 `v0.5.1` 修复 `Part::Extrusion` `Dir.Length` 回退与旧链基体先导，推动 `FreeCAD-library` 从 **`15.04% → 89.14%`**（`238/267`）、千件总榜从 **`76.27% → 96.78%`**（`931/962`，`B: 212 → 2`，`A: 0`，`INFRA: 0`）。
- **M6（已完成 · Phase 8.6 验收）**：升锁 `crosscad-ir@v1.4.5` + `MCP_FreeCAD_MechDog@v0.6.4`，全量开启 `verify_export(strict_intent=True, strict_fields=True)` 并上线 `sketch_intent_coverage` 聚合统计；复跑千件（`13m41s`，`930/962 = 96.67%`、`SKETCH_INTENT_UNEXPORTED=0`），产出 2.0 草图意图真实基线（`223` 模型 / `400` 草图 / 驱动尺寸保留率 `98.22%` / `0 RB`），精准披露 `fc_085` DogLeg 超时及 `fc_219`/`fc_225` `helix` 未声明字段。
- **M6.1（已完成 · Phase 9 验收）**：升锁 `crosscad-ir@v1.4.6` + `MCP_FreeCAD_MechDog@v0.6.6`，三件专项 **3/3 闭环**（`fc_085` 恢复 `PASS_CORE_STRICT`，`fc_219`/`fc_225` 未声明字段清零）；千件复跑 **`13m33s`** 达 **`931/962 = 96.78%`**（`S1: 960/962 = 99.79%`、`A=0`、`SKETCH_INTENT_UNEXPORTED=0`、`EXPORT_UNDECLARED_VENDOR_FIELD=0`），并输出 31 件残余样本对 `RFC-004` 各候选项的预期收益估算。
- **M6.2（已完成 · 验收）**：升锁 `MCP_FreeCAD_MechDog@v0.6.8`，千件复跑（2 分片 / `90s` / `24m42s`）严格主榜跃升至 **`940/962 = 97.71%`**（`FreeCAD-library 247/267 = 92.51%`，`+9` 新增通过；`circular_pattern 8/11`、`helix 1/2`、`sweep 1/4`；草图约束保留 **`98.54%`** / 尺寸保留 **`99.62%`**），并以 **OCCT `7.8.1`** 原位重算科学坐实 `8/8` 例 ISO 4762 螺钉仅差 `2.55e-15 ~ 2.28e-12`（重算参考 `948/962 = 98.54%`）。
- **M7（已完成 · 验收）**：升锁 `crosscad-ir@v1.5.0` + `MCP_FreeCAD_MechDog@v0.7.0`，上线 `Profile 1.5.0` 自动校验与采用度遥测；千件复跑（2 分片 / `90s` / `23m12s`）严格主榜 `937/962 = 97.40%`；定位 `v0.7.0` `Face.normalAt` 二次取反回归与 `P0-3 virtual_sharp` `0/445` 野生主轴锚点实情（已入 `RFC-005`）。
- **M7.1（已完成 · 交卷）**：升锁 `MCP_FreeCAD_MechDog@v0.7.2`（`0cee0dba`），千件复跑（2 分片 / `90s` / `20m41s`）严格主榜 **`939/962 = 97.61%`**（`FreeCAD-library 246/267 = 92.13%`），**`v0.7.0` `P0-4` 回归 7/7 闭环**（`chamfer 1/21 → 12/21`、`OCCT_DEGENERATE_CURVE 7 → 0`、`crosscad-ir/1.5` `6/16 → 11/16`），2.0 草图意图保留率创历史新高（约束 **`98.93%`**、尺寸 **`99.87%`**、全约束草图 **`144`**）。

---

## 关于我们 · 机械狗社区

本项目由 **[机械狗社区](https://mechdog.cn/about.html)** 发起人 **David（[@wudahua](https://github.com/wudahua)）** 发起维护。

**机械狗社区** 是一个专注于机械领域的互联网社群，通过分享「AI + 机械」工具与实践、设计图纸、技术文档、机械视频、招聘信息与采购/设计需求，已汇聚 **40 万+** 机械行业从业者。

### 社区平台矩阵（扫码入口见 [mechdog.cn/about.html](https://mechdog.cn/about.html)）

| 平台 | 名称 | 主要内容 |
| --- | --- | --- |
| **官网** | [机械狗社区（mechdog.cn）](https://mechdog.cn/) | 社区导航、AI+机械专题与官方扫码入口 |
| **微信公众号** | `机械图纸狗` / `机械视频狗` | 每日免费分享机械设计图纸、精选机械视频 |
| **微信小程序** | `极客共享` | 机械图纸搜索下载、视频学习、机械知识库 |
| **视频号 / 抖音 / B 站** | `机械狗社区` | 机械设计图纸与 AI+CAD 实战演示视频 |
| **微信交流群** | 社区微信群 | 每日图纸/视频分享与 AI 建模交流答疑 |
| **知识星球** | `机械狗 VIP 社区` | 机械加工、设备采购、委托设计等需求对接与深度资源 |

### 机械狗社区「AI + 机械」开源矩阵

| 方向 | 项目仓库 | 简介 | 许可证 |
| --- | --- | --- | --- |
| **跨 CAD 协议治理** | [CrossCAD-IR](https://github.com/wudahua/CrossCAD-IR) | 跨 CAD 特征图交换契约、Schema、校验包、合规测试集与能力矩阵 | MIT |
| **Creo 建模** | [MCP_CREO_MechDog](https://github.com/wudahua/MCP_CREO_MechDog) | 一句话生成可编辑原生特征树（草图/实体/钣金/装配/工程图/曲面），官方 Toolkit 驱动 | MIT |
| **SOLIDWORKS 建模** | [MCP_Solidworks_Mechdog](https://github.com/wudahua/MCP_Solidworks_Mechdog) | 逆向重建与三维建模：特征级 IR、确定性编译、装配与回环验证 | AGPL-3.0 |
| **SOLIDWORKS 仿真** | [Solidworks_ClashMate_MechDog](https://github.com/wudahua/Solidworks_ClashMate_MechDog) | 本机自动运行 Motion Analysis 运动仿真与姿态核验 | MIT |
| **SOLIDWORKS 工程图** | [Solidworks_AssetMate_MechDog](https://github.com/wudahua/Solidworks_AssetMate_MechDog) | 一条命令出工程图，覆盖出图、标注、自检与原生 BOM 明细表 | MIT |
| **CATIA V5 建模** | [MCP_CATIA_MechDog](https://github.com/wudahua/MCP_CATIA_MechDog) | 一句话生成可编辑原生特征树，COM Automation 驱动 | MIT |
| **FreeCAD 建模** | [MCP_FreeCAD_MechDog](https://github.com/wudahua/MCP_FreeCAD_MechDog) | 开源免费第 4 核，基于 OpenCASCADE（OCCT）实现可编辑参数化建模与跨核互通 | MIT |
| **千件压测与几何裁判** | [CrossCAD-IR-Bench](https://github.com/wudahua/CrossCAD-IR-Bench)（本项目） | 1,000 份开源参数化模型无头长尾压测（M7.1 `v1.5.0 / v0.7.2` 严格总榜 `97.61%`：DeepCAD `100%` / Fusion `98.97%` / 野生 FreeCAD `92.13%`；草图约束保留 `98.93%`）与第三方 OCCT 中立几何裁判 | MIT |

---

## 参与开发与许可证

- 提交 PR 前请先阅读 [AGENTS.md](AGENTS.md)，确保通过 `uv run pytest -q`、20 件烟测报告零漂移对比及三条红线检查；全部文本文件统一使用 **UTF-8 无 BOM + LF**。
- 问题反馈与新基准提议请提交至 [GitHub Issues](https://github.com/wudahua/CrossCAD-IR-Bench/issues)。
- **许可证**：[MIT](LICENSE)。外部数据集引用与许可边界见 [DATASET_LICENSES.md](DATASET_LICENSES.md)。
