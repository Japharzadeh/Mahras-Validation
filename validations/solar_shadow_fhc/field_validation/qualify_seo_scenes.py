"""Qualify a small, geographically stratified S-EO subset for a 3-D shadow comparison.

This stage downloads only the DSM-Max, Shadow-Max and RPC archives, extracts
files belonging to three predeclared AOIs, and inventories geospatial and solar
metadata. It intentionally emits no accuracy metrics until a valid one-to-one
DSM / timestamp / sun-angle / projected-mask registration is demonstrated.
"""
from __future__ import annotations
import csv, hashlib, json, os, platform, re, sys, tarfile, tempfile
from pathlib import Path
from huggingface_hub import HfApi, hf_hub_download
import numpy as np

DATASET = "emasquil/shadow-eo"
REVISION = None  # resolved to an immutable dataset commit before any download
AOIS = ("JAX_335", "OMA_893", "UCSD_204")
FILES = ("dsm_max.tar.gz", "shadows_max.tar.gz", "rpcs.tar.gz")
OUT = Path("validations/solar_shadow_fhc/field_validation/results/seo_scene_qualification")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_members(tf: tarfile.TarFile):
    for member in tf.getmembers():
        if not member.isfile():
            continue
        name = member.name.replace("\\", "/")
        if name.startswith("/") or ".." in Path(name).parts:
            continue
        yield member


def json_solar_fields(obj, prefix=""):
    found = {}
    if isinstance(obj, dict):
        for key, value in obj.items():
            key_text = str(key)
            path = f"{prefix}.{key_text}" if prefix else key_text
            key_norm = re.sub(r"[^a-z0-9]", "", key_text.lower())
            if any(token in key_norm for token in ("sun", "solar", "acquisition", "datetime", "timestamp", "azimuth", "elevation", "offnadir")):
                if isinstance(value, (str, int, float, bool)) or value is None:
                    found[path] = value
            found.update(json_solar_fields(value, path))
    elif isinstance(obj, list):
        for i, value in enumerate(obj[:100]):
            found.update(json_solar_fields(value, f"{prefix}[{i}]"))
    return found


def inspect_raster(path: Path):
    try:
        import rasterio
        with rasterio.open(path) as ds:
            return {
                "driver": ds.driver, "width": ds.width, "height": ds.height,
                "count": ds.count, "dtypes": list(ds.dtypes),
                "crs": str(ds.crs) if ds.crs else None,
                "transform": list(ds.transform)[:6],
                "bounds": list(ds.bounds),
                "nodata": ds.nodata,
                "tags": ds.tags(),
            }
    except Exception as exc:
        return {"rasterio_error": str(exc)}


def main():
    revision = HfApi().dataset_info(DATASET).sha
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "extracted").mkdir(exist_ok=True)
    inventory, extracted, archive_info = [], [], {}
    with tempfile.TemporaryDirectory(prefix="seo_field_") as tmp:
        tmpdir = Path(tmp)
        for filename in FILES:
            archive = Path(hf_hub_download(
                repo_id=DATASET, filename=filename, repo_type="dataset",
                revision=revision,
            ))
            archive_info[filename] = {
                "size_bytes": archive.stat().st_size,
                "sha256": sha256(archive),
            }
            with tarfile.open(archive, "r:gz") as tf:
                members = list(safe_members(tf))
                matches = [m for m in members if any(aoi.lower() in m.name.lower() for aoi in AOIS)]
                if not matches:
                    raise RuntimeError(f"No selected AOI members found in {filename}; inspect archive layout")
                for member in matches:
                    row = {"archive": filename, "member": member.name,
                           "size_bytes": member.size, "aoi_matches": [a for a in AOIS if a.lower() in member.name.lower()]}
                    inventory.append(row)
                    # Only selected AOI files are extracted; reject oversized single members.
                    if member.size > 2_000_000_000:
                        row["extraction_status"] = "skipped_member_over_2GB"
                        continue
                    target = tmpdir / Path(member.name).name
                    source = tf.extractfile(member)
                    if source is None:
                        row["extraction_status"] = "unreadable"
                        continue
                    with source, target.open("wb") as out:
                        while True:
                            chunk = source.read(1024 * 1024)
                            if not chunk:
                                break
                            out.write(chunk)
                    row["extraction_status"] = "extracted"
                    row["extracted_sha256"] = sha256(target)
                    row["raster_metadata"] = inspect_raster(target)
                    if target.suffix.lower() == ".json":
                        try:
                            data = json.loads(target.read_text(encoding="utf-8"))
                            row["json_top_level_keys"] = list(data)[:100] if isinstance(data, dict) else None
                            row["candidate_solar_metadata"] = json_solar_fields(data)
                        except Exception as exc:
                            row["json_error"] = str(exc)
                    dest = OUT / "extracted" / f"{len(extracted):04d}_{target.name}"
                    dest.write_bytes(target.read_bytes())
                    row["saved_filename"] = dest.name
                    extracted.append(row)
    csv_path = hf_hub_download(repo_id=DATASET, filename="curated_aois_v3.csv",
                               repo_type="dataset", revision=revision)
    with open(csv_path, newline="", encoding="utf-8") as f:
        aoi_rows = list(csv.DictReader(f))
    aoi_names = {r.get("aoi_name") for r in aoi_rows}
    missing_aois = [a for a in AOIS if a not in aoi_names]
    if missing_aois:
        raise RuntimeError(f"AOIs not found in curated list: {missing_aois}")
    solar_metadata_count = sum(bool(x.get("candidate_solar_metadata")) for x in extracted)
    raster_count = sum(bool(x.get("raster_metadata", {}).get("width")) for x in extracted)
    report = {
        "schema_version": 1,
        "status": "scene_asset_qualification_only",
        "dataset": DATASET, "revision": revision,
        "dataset_paper": "Masquil et al., CVPR Workshops 2025",
        "selected_aois": list(AOIS),
        "archives": archive_info,
        "member_count": len(inventory),
        "extracted_member_count": len(extracted),
        "raster_metadata_count": raster_count,
        "json_with_candidate_solar_fields": solar_metadata_count,
        "inventory": inventory,
        "extracted_metadata": extracted,
        "methodological_gate": {
            "dsm_available": any("dsm_max" in x["archive"] and x.get("extraction_status") == "extracted" for x in inventory),
            "shadow_mask_available": any("shadows_max" in x["archive"] and x.get("extraction_status") == "extracted" for x in inventory),
            "rpc_available": any("rpcs" in x["archive"] and x.get("extraction_status") == "extracted" for x in inventory),
            "same_image_acquisition_solar_geometry_verified": False,
            "direct_3d_mahras_accuracy_metrics_emitted": False,
        },
        "environment": {
            "python": sys.version, "platform": platform.platform(),
            "numpy": np.__version__, "github_sha": os.getenv("GITHUB_SHA"),
            "github_run_id": os.getenv("GITHUB_RUN_ID"),
        },
    }
    (OUT / "metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\\n", encoding="utf-8")
    lines = [
        "# S-EO scene qualification",
        "",
        f"- Immutable revision: `{revision}`",
        f"- AOIs: {', '.join(AOIS)}",
        f"- Archive members matched: {len(inventory)}",
        f"- Selected files extracted: {len(extracted)}",
        f"- Raster metadata records: {raster_count}",
        f"- JSON files with candidate solar/acquisition fields: {solar_metadata_count}",
        "",
        "## Interpretation",
        "",
        "This is a scene-asset and metadata qualification stage. It is not yet a Mahras accuracy result.",
        "The next comparison is permitted only after DSM, exact acquisition sun geometry, RPC projection,",
        "and the corresponding shadow mask are proven to refer to the same image acquisition.",
        "S-EO masks are generated from DSM and sun position, so this is a geometric cross-check, not",
        "independent human-observed field truth.",
        "",
        "See metrics.json for file hashes, georeferencing, archive-member paths and candidate metadata.",
    ]
    (OUT / "report.md").write_text("\\n".join(lines) + "\\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"], "revision": revision, "selected_aois": AOIS,
        "member_count": len(inventory), "extracted_member_count": len(extracted),
        "raster_metadata_count": raster_count,
        "json_with_candidate_solar_fields": solar_metadata_count,
    }, indent=2))


if __name__ == "__main__":
    main()
