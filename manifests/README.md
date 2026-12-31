# Manifests

This directory stores **only lightweight JSON manifests** and the 20 self-authored MIT synthetic smoke fixtures (`fixtures/synthetic_20/`).

- `smoke_20_synthetic_mit.json` — 20 built-in 100% MIT synthetic fixtures covering direct `crosscad-ir/1.4`, `deepcad_to_ir14`, and `fusion_to_ir14` pipelines (zero external network dependency).
- `sample_300_seed20261231.json` — Stratified 300-item open-source benchmark index (`seed=20261231`, **zero external CAD models committed**):
  - `deepcad`: 150 items from public `TruongSinhAI/deepcad_prompt_json` (`test_cleaned.jsonl`, SHA-256 verified)
  - `freecad_library`: 90 items from `FreeCAD/FreeCAD-library` pinned at commit `398e28462638aa1ce4d234d187b169a271d557bf` (SHA-256 verified)
  - `fusion360_gallery`: 60 items from public `chandar-lab/Fusion360-ds` (`validation` split, CC-BY-NC-4.0, SHA-256 verified; upstream Autodesk S3 bucket returns `403 AccessDenied` per `AutodeskAILab/Fusion360GalleryDataset#113`)
- `sample_1000_seed20261231.json` — Stratified 1,000-item open-source benchmark index (`seed=20261231`, **zero external CAD models committed**):
  - `deepcad`: 500 items from `TruongSinhAI/deepcad_prompt_json` (`test_cleaned.jsonl`, SHA-256 verified)
  - `freecad_library`: 300 items from `FreeCAD/FreeCAD-library` pinned at commit `398e28462638aa1ce4d234d187b169a271d557bf` (SHA-256 verified)
  - `fusion360_gallery`: 200 items from `chandar-lab/Fusion360-ds` (`validation` split, CC-BY-NC-4.0, SHA-256 verified)
