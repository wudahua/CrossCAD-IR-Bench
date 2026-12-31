# Manifests

This directory stores **only lightweight JSON manifests** and the 20 self-authored MIT synthetic smoke fixtures (`fixtures/synthetic_20/`).

- `smoke_20_synthetic_mit.json` — 20 built-in 100% MIT synthetic fixtures covering direct `crosscad-ir/1.4`, `deepcad_to_ir14`, and `fusion_to_ir14` pipelines (zero external network dependency).
- Future M2/M3 manifests (`sample_300_seed20261231.json`, `sample_1000_seed20261231.json`) store **only** `{dataset, item_id, license, fetch_mode, pinned_commit/source_ref, archive_member, sha256}` — zero external CAD models are committed.
