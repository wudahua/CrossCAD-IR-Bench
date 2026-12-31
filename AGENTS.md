# AGENTS.md — CrossCAD-IR-Bench Guidelines

## Repository Scope & Three Red Lines

1. **Zero external models in Git**: Never download into tracked paths or commit DeepCAD, FreeCAD-library, or Fusion 360 Gallery model files (`*.FCStd`, `*.step`, `*.stp`, `*.brep`, `*.7z`, `*.tar.gz`). Runtime downloads belong strictly in `.cache/datasets/` (git-ignored). Keep repository size `< 5 MB`.
2. **MIT Clean-Room isolation**: Never copy external geometry coordinates or derived models into `wudahua/CrossCAD-IR`. Distill any `A_protocol_semantic` gap into a fresh, independently dimensioned MIT synthetic minimal reproducer.
3. **Zero AGPL-3.0 migration**: Never copy code from `MCP_Solidworks_Mechdog`. Collaborate via `crosscad-ir@v1.4.2` (MIT) and `MCP_FreeCAD_MechDog` (MIT).

## Architecture & Coding Rules

- Host modules under `src/crosscad_bench/` MUST NOT import `FreeCAD`, `Part`, `PartDesign`, or `Sketcher` at top level. All FreeCAD/OCCT operations run inside isolated subprocess workers (`_occt_worker.py`, `freecad_mcp.crosscad.compiler`).
- All text, JSON, JSONL, YAML, Python, and Markdown files MUST use **UTF-8 without BOM + LF line endings**.
- Generated reports (`SUMMARY.md`, `summary.json`, `node_coverage.json`, `triage_A_candidates.json`) MUST be **deterministic with zero clock drift** (no timestamps, no absolute local paths, sorted keys/rows).
- Fetch errors and rate limits (`FETCH_RATE_LIMITED`) MUST be classified as `INFRA_FETCH_ERROR`, never as `A_protocol_semantic`.

## Local Development & Verification

```bash
uv sync --python 3.12 --extra freecad --extra dev
# Point to local FreeCADCmd binary (JSON argv array):
# PowerShell: $env:FREECAD_TEST_COMMAND = '["D:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe"]'
# Bash:       export FREECAD_TEST_COMMAND='["/usr/bin/freecadcmd"]'
uv run pytest -q
uv run crosscad-bench run-headless --manifest manifests/smoke_20_synthetic_mit.json --out /tmp/smoke_20.jsonl --with-referee
uv run crosscad-bench report --input /tmp/smoke_20.jsonl --out-md reports/latest_smoke_20.md
```

## CrossCAD-IR 异步协同（免 QQ）
- 开工先按 `collab-board` 标签动态查活跃总看板：`gh issue list --repo wudahua/CrossCAD-IR --label collab-board --state open --limit 1 --json number,title`，再跑 `gh issue view <看板号> --repo wudahua/CrossCAD-IR --comments`，仅处理最新 `[TO:BENCH]` 或 `[TO:ALL]` 卡片。
- 提 PR 正文必须包含 `Refs #<看板号>`、改动摘要、门禁结果与实测版本；若更新 `reports/latest_smoke_20.md`，确保通过确定性零漂移对比。
- 修补被打回或 CI 红叉 PR 前先读：`gh pr view <PR号> --repo wudahua/CrossCAD-IR --comments`，按 `[CI:NEEDS_FIX]` / `[CHANGES_REQUESTED]` 逐条修复后推送原分支。
- 向活跃总看板发 `[FROM:BENCH]` 仅发 ≤8 行里程碑短卡（PR 绿通交卷 / 卡点需拍板 / 切下一阶段；明细放本仓报告或 PR 评论区），发中文/反引号内容统一用 UTF-8 文件配合 `--body-file`；看到 PR 评论区 `[MERGED]` 后再拉取最新 `origin/main` 领取下一张任务卡。
