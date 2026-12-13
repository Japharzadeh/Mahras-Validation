# Raw validation artifact inventory

This directory documents the four downloaded GitHub Actions artifact archives inspected on 2026-12-13. The archive payloads themselves are **not** stored in this repository yet; this file is an inventory, not a substitute for the raw files.

| Archive | Size | Files | SHA-256 |
|---|---:|---:|---|
| taser-stage01-current.zip | 392,837 bytes | 11 | `b52d1c9f4851bd639332dba191ae7ed6598a15db89d3d4cd239715657e477499` |
| taser-stage02-current.zip | 1,524,083 bytes | 29 | `f685042312bcca9041454afe4347ee3963dcf493285bc3009321f986e8eeaa3a` |
| taser-stage03-current.zip | 101,709 bytes | 12 | `1b8502f24979667b5c66e7257c8c90eb1dc24e5b88ab0c7614fbf369113556be` |
| taser-analytic-current.zip | 3,276 bytes | 3 | `926950d11edb1afe6b9d42554b24b15c833bc42cf28a1d0977b0f5e99bf3d5f1` |

The downloaded archives contain, among other items:

- Stage 01: three AHN4 DSM `.npz` files, per-scene geometry JSON, summary CSV/JSON, and source-tile metadata.
- Stage 02: AHN4 and Glacier Peak DSM `.npz` files, real-geometry JSON, a GeoPackage tile index, selection metadata, statistical report, repeated-measurement CSV, summary JSON, and chart.
- Stage 03: deterministic timing measurements, Monte Carlo seed measurements, budget/method/ablation CSVs, summary JSON, charts, and report.
- Analytic: synthetic benchmark CSV/JSON and SVG.

The original GitHub Actions artifact IDs, run IDs, and artifact-level checksums are recorded in [ARTIFACTS.md](../ARTIFACTS.md). Those GitHub artifact download URLs are temporary and expire; this inventory does not make them permanent.

**Outstanding:** the actual archive bytes and their contained raw datasets must still be committed to this public repository (or attached to a permanent public release).