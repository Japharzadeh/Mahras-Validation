# Raw validation artifact inventory

This directory documents the four downloaded GitHub Actions artifact archives inspected on 2026-12-13. Their individual ZIP payloads are **not** committed to this repository.

| Archive | Size | Files | SHA-256 |
|---|---:|---:|---|
| taser-stage01-current.zip | 392,837 bytes | 11 | `b52d1c9f4851bd639332dba191ae7ed6598a15db89d3d4cd239715657e477499` |
| taser-stage02-current.zip | 1,524,083 bytes | 29 | `f685042312bcca9041454afe4347ee3963dcf493285bc3009321f986e8eeaa3a` |
| taser-stage03-current.zip | 101,709 bytes | 12 | `1b8502f24979667b5c66e7257c8c90eb1dc24e5b88ab0c7614fbf369113556be` |
| taser-analytic-current.zip | 3,276 bytes | 3 | `926950d11edb1afe6b9d42554b24b15c833bc42cf28a1d0977b0f5e99bf3d5f1` |

The four ZIPs were bundled for delivery in this conversation as `Mahras-Validation-Raw-Artifacts-2026-12-13.zip` (2,012,630 bytes). The bundle SHA-256 is `c73d8691e58dede652952969b630180fc5703ddc7d9c80c4e9315276e481891c`. The ZIP integrity test passed. The bundle is available as a conversation attachment, **not as a permanent public GitHub download**.

Contents include:
- Stage 01: AHN4 DSM `.npz` files, per-scene geometry JSON, summary CSV/JSON, and source-tile metadata.
- Stage 02: AHN4 and Glacier Peak DSM `.npz` files, real-geometry JSON, GeoPackage tile index, selection metadata, statistical report, repeated-measurement CSV, summary JSON, and chart.
- Stage 03: deterministic timing measurements, Monte Carlo seed measurements, budget/method/ablation CSVs, summary JSON, charts, and report.
- Analytic: synthetic benchmark CSV/JSON and SVG.

The original GitHub Actions artifact IDs, run IDs, and artifact-level checksums are recorded in [ARTIFACTS.md](../ARTIFACTS.md). Those GitHub artifact download URLs are temporary and expire.

**Remaining publication step:** upload the bundled ZIP (or its four constituent archives) to a GitHub Release or commit the raw files. The connected GitHub actions available in this session support repository files and Git objects but do not expose release-asset upload or binary file upload from the local attachment. No public raw-archive URL is claimed until that upload is actually completed.