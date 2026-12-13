# Raw validation artifact inventory

This directory documents the four downloaded GitHub Actions artifact archives inspected on 2026-12-13. Their individual ZIP payloads are **not** committed to this repository.

| Archive | Size | Files | SHA-256 |
|---|---:|---:|---|
| taser-stage01-current.zip | 392,837 bytes | 11 | `b52d1c9f4851bd639332dba191ae7ed6598a15db89d3d4cd239715657e477499` |
| taser-stage02-current.zip | 1,524,083 bytes | 29 | `f685042312bcca9041454afe4347ee3963dcf493285bc3009321f986e8eeaa3a` |
| taser-stage03-current.zip | 101,709 bytes | 12 | `1b8502f24979667b5c66e7257c8c90eb1dc24e5b88ab0c7614fbf369113556be` |
| taser-analytic-current.zip | 3,276 bytes | 3 | `926950d11edb1afe6b9d42554b24b15c833bc42cf28a1d0977b0f5e99bf3d5f1` |

The four original ZIPs were bundled for delivery in the conversation as `Mahras-Validation-Raw-Artifacts-2026-12-13.zip` (2,012,630 bytes; SHA-256 `c73d8691e58dede652952969b630180fc5703ddc7d9c80c4e9315276e481891c`). This is the original Actions-artifact bundle and remains available as a conversation attachment.

## Public downloadable evidence package

A repository workflow now packages the evidence already committed under `evidence/`, plus the results catalog and root README, into a ZIP and publishes it as a GitHub Actions artifact.

- Workflow: [Package validation evidence](../../actions/workflows/package-validation-evidence.yml)
- Successful package run: [Run #1](../../actions/runs/49165163966)
- Public workflow artifact: **Mahras-Validation-Evidence**
- Artifact ID: `16697533355`
- Package ZIP SHA-256: `a3a7f2d2c3f1944fd0c8e511be6d0c6f4ae576a8395cd531254da113983827cf`
- Retention: 90 days from the workflow run.

The package is generated from the public repository's tracked evidence mirror. It is **not byte-for-byte identical** to the four original Actions ZIPs listed above. The original four ZIP payloads have not been uploaded as a permanent GitHub Release asset because the connected GitHub integration does not expose binary release-asset upload.

## Package contents

- Stage 01: AHN4 DSM `.npz` files, per-scene geometry JSON, summary CSV/JSON, and source-tile metadata.
- Stage 02: AHN4 and Glacier Peak DSM `.npz` files, real-geometry JSON, GeoPackage tile index, selection metadata, statistical report, repeated-measurement CSV, summary JSON, and chart.
- Stage 03: deterministic timing measurements, Monte Carlo seed measurements, budget/method/ablation CSVs, summary JSON, charts, and report.
- Analytic: synthetic benchmark CSV/JSON and SVG.

The original GitHub Actions artifact IDs, run IDs, and artifact-level checksums are recorded in [ARTIFACTS.md](../ARTIFACTS.md). Original Actions artifact download URLs are temporary and expire.
