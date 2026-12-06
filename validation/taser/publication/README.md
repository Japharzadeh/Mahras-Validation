# TASER publication evidence archive

This directory is the publication-oriented, version-controlled archive for the real-LiDAR validation stages. It separates immutable experimental outputs from interpretation and manuscript-facing summaries.

## Stage 03 source execution

- Repository: `Japharzadeh/Mahras`
- Branch: `feature/solar-structures`
- Source workflow run: [47162466917](https://github.com/Japharzadeh/Mahras/actions/runs/47162466917)
- Source commit: `cebe359f4815c66971d203208841f4cecff35d4c`
- Source artifact: `taser-stage03-comparative-ablation-47162466917`
- Artifact ID: `15761828992`
- Artifact SHA-256: `066922e6f1bd86308a414765512eb74975dff9911621477490cea6eaf0398e83`
- Source artifact created: 2026-12-03T19:01:35Z
- Artifact expiration at retrieval: 2027-01-02T19:01:34Z

The source artifact was retrieved and inspected before preparing this archive. The original Stage 03 report, CSVs, JSON, SVG figures, and Stage 03 input provenance files are preserved by the manual archival workflow in `archive_stage03_artifact.yml`.

## Stage 03 report

- [Original comparative and ablation report](stage03/STAGE03_COMPARATIVE_ABLATION_REPORT.md)
- [Data dictionary](stage03/DATA_DICTIONARY.md)
- [Article evidence matrix](stage03/ARTICLE_EVIDENCE_MATRIX.md)

## Archived Stage 03 payload — verified

The archival workflow completed successfully:

- Archive workflow run: [47228553724](https://github.com/Japharzadeh/Mahras/actions/runs/47228553724)
- Archive commit: [03ddab9988cd4b35504d07125007ea2b3ef1f370](https://github.com/Japharzadeh/Mahras/commit/03ddab9988cd4b35504d07125007ea2b3ef1f370)
- Source artifact ZIP SHA-256: `066922e6f1bd86308a414765512eb74975dff9911621477490cea6eaf0398e83`
- File-level SHA-256 manifest: [MANIFEST.sha256](stage03/MANIFEST.sha256)
- Source metadata: [SOURCE_METADATA.json](stage03/SOURCE_METADATA.json)

Archived source payload includes 9 result files (report, 5 CSV/JSON datasets and 2 SVG figures) plus 3 Stage 01/selection input-provenance JSON files. The archive job checked the required payload and committed the files. The file-level checksums recorded in the manifest were independently compared with the downloaded source artifact during this session.

### Original figures

- [Ablation: error and ray count](stage03/raw/stage03_ablation_error_and_rays.svg)
- [Monte Carlo error versus budget](stage03/raw/stage03_mc_budget_error.svg)

### Raw machine-readable data

- [Deterministic measurements — 2,280 rows](stage03/raw/stage03_deterministic_method_measurements.csv)
- [Monte Carlo seed measurements — 720 rows](stage03/raw/stage03_monte_carlo_seed_measurements.csv)
- [Per-method summary — 78 rows](stage03/raw/stage03_method_summary.csv)
- [Ablation summary — 42 rows](stage03/raw/stage03_ablation_summary.csv)
- [Budget comparison — 48 rows](stage03/raw/stage03_budget_comparison.csv)
- [Full structured summary](stage03/raw/stage03_summary.json)

## Directory contract

After the archival workflow completes:

- `stage03/raw/`: exact benchmark report, machine-readable result tables, raw deterministic timings, Monte Carlo seed-level observations, summary JSON, and original SVG figures.
- `stage03/inputs/`: Stage 01/02 input summaries and case-selection provenance shipped with the source artifact.
- `stage03/MANIFEST.sha256`: SHA-256 checksums for every archived source file.
- `stage03/SOURCE_METADATA.json`: source run, commit, artifact identity and archive metadata.
- `stage03/DATA_DICTIONARY.md`: column-level interpretation and units.
- `stage03/ARTICLE_EVIDENCE_MATRIX.md`: which claims are supported, conditional, or not supported by this experiment.

## Scientific interpretation boundary

A green workflow means that the declared computation completed. It does not by itself establish algorithmic superiority or physical validity. The Stage 03 reference is a dense uniform midpoint computation on the same DSM-derived geometry and ray model; it is a numerical comparator, not field ground truth. The six cases are fixed benchmark cases, not a random sample of all sites.

Do not claim a wall-clock speedup from ray-count reduction. Do not describe the current experiment as PV energy-yield validation or field validation. The current executable model is direct-beam, point-Sun geometric shadow-area integration on a horizontal rectangular receiver with opaque triangle obstacles.

## Reproduction

Run the workflow `Archive TASER Stage 03 benchmark artifact` manually with:

- `source_run_id=47162466917`
- `artifact_name=taser-stage03-comparative-ablation-47162466917`

The workflow downloads the artifact from the original run, preserves its payload, writes checksums and source metadata, and commits the archive to the current branch. It does not recompute or alter benchmark measurements.
