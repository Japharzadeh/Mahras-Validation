"""Audit a bounded sample of human-verified aerial shadow data for field-validation readiness.

This is dataset intake/QC only. It deliberately does not claim validation of Mahras
ray tracing because the benchmark does not provide co-registered DSM/3D occluders
and acquisition-time solar geometry for each patch.
"""
from __future__ import annotations
import hashlib, json, os, platform, sys
from pathlib import Path
import numpy as np
from PIL import Image
from huggingface_hub import HfApi, hf_hub_download

REPO = "shagunmittal/ShadowTransfer"
REVISION = "5bef90e"  # DOI-tagged paper release, not a floating main branch
FOLD = "data_loco/fold_0_holdout_phoenix/highres"
OUT = Path("validations/solar_shadow_fhc/field_validation/results/shadowtransfer_intake")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    api = HfApi()
    files = api.list_repo_files(repo_id=REPO, repo_type="dataset", revision=REVISION)
    required = [
        f"{FOLD}/metadata_test.json",
    ]
    missing = [name for name in required if name not in files]
    if missing:
        raise RuntimeError(f"Dataset release missing required metadata: {missing}")
    meta_path = Path(hf_hub_download(REPO, required[0], repo_type="dataset", revision=REVISION))
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    if not metadata:
        raise RuntimeError("Empty held-out test metadata")
    if any(item.get("split") != "test" for item in metadata):
        raise RuntimeError("Requested subset contains non-test rows")
    image_dir = OUT / "images"
    mask_dir = OUT / "masks"
    image_dir.mkdir(exist_ok=True)
    mask_dir.mkdir(exist_ok=True)
    rows = []
    for item in metadata:
        filename = item.get("original_filename")
        if not filename:
            raise RuntimeError("Metadata row lacks original_filename")
        rel_image = f"{FOLD}/test/images/{filename}"
        rel_mask = f"{FOLD}/test/masks/{filename}"
        if rel_image not in files or rel_mask not in files:
            raise RuntimeError(f"Missing image/mask pair for {filename}")
        ip = Path(hf_hub_download(REPO, rel_image, repo_type="dataset", revision=REVISION))
        mp = Path(hf_hub_download(REPO, rel_mask, repo_type="dataset", revision=REVISION))
        with Image.open(ip) as im:
            image = np.asarray(im.convert("RGB"))
        with Image.open(mp) as im:
            mask = np.asarray(im.convert("L"))
        if image.shape[:2] != mask.shape[:2]:
            raise RuntimeError(f"Image/mask dimensions differ for {filename}")
        values = set(np.unique(mask).tolist())
        if not values.issubset({0, 255}):
            raise RuntimeError(f"Unexpected binary-mask values for {filename}: {sorted(values)}")
        rows.append({
            "filename": filename,
            "city": item.get("city"),
            "resolution": item.get("resolution"),
            "split": item.get("split"),
            "center_lon": item.get("center_lon"),
            "center_lat": item.get("center_lat"),
            "tile_name": item.get("tile_name"),
            "pair_id": item.get("pair_id"),
            "shadow_types": item.get("shadow_types", []),
            "width_px": int(image.shape[1]),
            "height_px": int(image.shape[0]),
            "shadow_pixel_fraction": float(np.mean(mask == 255)),
            "image_sha256": sha256(ip),
            "mask_sha256": sha256(mp),
        })
    if len(rows) != len(metadata):
        raise RuntimeError("Not all metadata test rows were audited")
    fractions = np.asarray([r["shadow_pixel_fraction"] for r in rows], dtype=float)
    report = {
        "schema_version": 1,
        "status": "dataset_intake_qc_only_not_mahras_field_validation",
        "dataset": REPO,
        "revision": REVISION,
        "doi": "10.57967/hf/11483",
        "subset": f"{FOLD}/test",
        "sample_count": len(rows),
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "numpy": np.__version__,
            "commit": os.getenv("GITHUB_SHA"),
            "run_id": os.getenv("GITHUB_RUN_ID"),
        },
        "summary": {
            "mean_shadow_pixel_fraction": float(fractions.mean()),
            "median_shadow_pixel_fraction": float(np.median(fractions)),
            "min_shadow_pixel_fraction": float(fractions.min()),
            "max_shadow_pixel_fraction": float(fractions.max()),
            "empty_mask_count": int(np.sum(fractions == 0)),
            "full_mask_count": int(np.sum(fractions == 1)),
        },
        "samples": rows,
        "methodological_gate": {
            "human_verified_shadow_masks": True,
            "co_registered_3d_surface_or_lidar_for_each_patch": False,
            "per_image_acquisition_timestamp_and_solar_angles": False,
            "therefore_suitable_for": [
                "human-annotated aerial shadow-mask dataset quality audit",
                "future image-space shadow segmentation benchmark",
            ],
            "not_yet_suitable_for": [
                "quantitative validation of Mahras 3D ray-tracing shadow geometry",
                "direct geometric comparison of simulated shadow polygons with observed shadows",
            ],
        },
    }
    (OUT / "metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (OUT / "report.md").write_text(
        "# ShadowTransfer dataset intake audit\n\n"
        f"- Dataset revision: `{REVISION}`\n- Held-out subset: `{FOLD}/test`\n"
        f"- Audited image/mask pairs: **{len(rows)}**\n"
        f"- Mean annotated shadow-pixel fraction: **{fractions.mean():.4f}**\n\n"
        "## Interpretation gate\n\n"
        "This run audits the integrity and composition of a human-verified aerial shadow-mask subset. "
        "It does **not** validate Mahras 3D ray tracing: this dataset release does not provide "
        "co-registered per-patch LiDAR/DSM geometry and per-image acquisition timestamps/solar angles "
        "needed to run the same forward geometric experiment. The image-space labels can support a "
        "separate shadow-segmentation study, not a direct 3D shadow-casting accuracy claim.\n",
        encoding="utf-8",
    )
    print(json.dumps({"sample_count": len(rows), "summary": report["summary"], "status": report["status"]}, indent=2))


if __name__ == "__main__":
    main()
