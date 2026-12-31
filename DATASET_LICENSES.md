# Dataset Licenses & Zero-Model-in-Git Policy

`wudahua/CrossCAD-IR-Bench` distributes **code, manifests, synthetic MIT smoke fixtures, and aggregated statistics only** under the [MIT License](LICENSE).

## Zero External Models in Git

1. **No external CAD model files are ever committed to this repository.**
   - Files such as `*.FCStd`, `*.step`, `*.stp`, `*.brep`, `*.smt`, `*.7z`, and `*.tar.gz` are blocked by `.gitignore` and checked in CI.
   - All external evaluation datasets are downloaded on demand at runtime into `.cache/datasets/` (git-ignored) and verified against SHA-256 digests recorded in `manifests/*.json`.
2. **MIT Clean-Room isolation for `CrossCAD-IR`.**
   - Raw external geometry coordinates, topology, or derived model files MUST NOT be copied back into `wudahua/CrossCAD-IR`.
   - Any confirmed `A_protocol_semantic` gap must be distilled into a **new, minimal, independently dimensioned MIT synthetic fixture** with zero external lineage before proposing changes (e.g., `RFC-004`) to the protocol repository.
3. **Zero AGPL-3.0 code migration.**
   - No source code from `MCP_Solidworks_Mechdog` (AGPL-3.0) is copied into this repository. Only MIT packages (`crosscad-ir`, `MCP_FreeCAD_MechDog`) are used.

---

## External Benchmark Datasets (Referenced by Manifest Only)

| Track | Dataset | Upstream Repository / Source | License | Restrictions & Usage Notes |
| --- | --- | --- | --- | --- |
| Track 1 | **DeepCAD** (`cad_json`) | https://github.com/rundiwu/DeepCAD | Academic / Onshape Terms | Research benchmarking only. Fetched via 3-tier fallback (`BENCH_DATA_MIRROR_URL`/`--local-archive-dir` → Hugging Face mirror with optional `HF_TOKEN` → official/HyperAI archive). Never committed. |
| Track 2 | **FreeCAD-library** (`.FCStd`) | https://github.com/FreeCAD/FreeCAD-library | LGPL-2.1 / CC-BY-3.0 (per part) | Referenced strictly by pinned 40-char Git commit SHA + relative path + SHA-256. Never committed. |
| Track 3 | **Fusion 360 Gallery Reconstruction** | https://github.com/AutodeskAILab/Fusion360GalleryDataset | **CC BY-NC 4.0** (Non-Commercial) | Strictly limited to **non-commercial research and interoperability evaluation**. Downloaded selectively from official AWS S3 (`fusion-360-gallery-dataset.s3.us-west-2.amazonaws.com/reconstruction/`), target members extracted, and source `.7z` deleted immediately. |

## Built-in Smoke Fixtures (MIT)

- `manifests/fixtures/synthetic_20/` contains **20 minimal synthetic fixtures authored from scratch** for this repository under the MIT License (`zero external provenance`).
- These fixtures exist solely to keep PR CI fast (`< 3 min`), offline, deterministic, and legally clean.

## Citations

If you publish benchmark results using the external tracks, please cite the original dataset papers:

- **DeepCAD**: Wu, R., Xiao, C., & Zheng, C. (2021). *DeepCAD: A Deep Generative Network for Computer-Aided Design Models*. ICCV 2021.
- **Fusion 360 Gallery**: Willis, K. D. D., Pu, Y., Luo, J., Chu, H., Du, T., Lambourne, J. G., Solar-Lezama, A., & Matusik, W. (2021). *Fusion 360 Gallery: A Dataset and Environment for Programmatic CAD Construction from Human Design Sequences*. ACM TOG (SIGGRAPH 2021).
- **FreeCAD-library**: FreeCAD Community Contributors. *FreeCAD Parts Library*. https://github.com/FreeCAD/FreeCAD-library.
