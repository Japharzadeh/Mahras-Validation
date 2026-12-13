"""Discover a NOAA-hosted USGS Glacier Peak LiDAR tile by its GeoPackage footprint.

The NOAA Coast PDS page republishes the 2014–2015 USGS Glacier Peak point
cloud in public S3 and provides a GeoPackage tile index. This script uses the
footprint geometry rather than guessing an MGRS tile name.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import time
from typing import Any
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

from pyproj import CRS, Transformer
from shapely import wkb
from shapely.geometry import Point, box

DATASET_ID = "WA_GlacierPeak_2014"
DATASET_ROOT = "https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/laz/geoid18/9042/"
INDEX_URL = DATASET_ROOT + "tileindex_wa2014_glacier_peak_m9042.gpkg"
TARGET = (-121.113, 48.112)  # lon, lat — Glacier Peak summit, Washington
USGS_METADATA_URL = (
    "https://www.fisheries.noaa.gov/inport/item/58960/full-list"
)
USGS_TECHNICAL_REPORT_URL = (
    DATASET_ROOT + "supplemental/USGS_Glacier_Peak_LiDAR_Technical_Report.pdf"
)


def _download(url: str, destination: Path, timeout: float = 120.0) -> dict[str, Any]:
    request = Request(
        url, headers={"User-Agent": "Mahras-TASER-RealGeometry/1.0"}
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    size = 0
    with urlopen(request, timeout=timeout) as response, destination.open("wb") as stream:
        status = int(getattr(response, "status", 200))
        if not 200 <= status < 300:
            raise RuntimeError(f"Unexpected HTTP status {status} for {url}")
        for chunk in iter(lambda: response.read(1024 * 1024), b""):
            stream.write(chunk)
            digest.update(chunk)
            size += len(chunk)
    if size < 1024:
        raise RuntimeError(f"Index download is unexpectedly small ({size} bytes): {url}")
    return {
        "url": url, "http_status": status, "file_size_bytes": size,
        "sha256": digest.hexdigest(), "retrieved_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _gpkg_blob_to_wkb(blob: bytes) -> bytes:
    if len(blob) < 8 or blob[:2] != b"GP":
        raise ValueError("Invalid GeoPackage geometry blob")
    flags = blob[3]
    envelope_indicator = (flags >> 1) & 0x07
    envelope_lengths = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}
    if envelope_indicator not in envelope_lengths:
        raise ValueError(f"Unsupported GeoPackage envelope code: {envelope_indicator}")
    start = 8 + envelope_lengths[envelope_indicator]
    if start >= len(blob):
        raise ValueError("GeoPackage geometry blob contains no WKB")
    return blob[start:]


def _layer_info(connection: sqlite3.Connection) -> tuple[str, str, int]:
    row = connection.execute(
        "SELECT table_name FROM gpkg_contents WHERE data_type='features' ORDER BY table_name LIMIT 1"
    ).fetchone()
    if not row:
        raise RuntimeError("GeoPackage has no feature layer")
    table = str(row[0])
    geom = connection.execute(
        "SELECT column_name, srs_id FROM gpkg_geometry_columns WHERE table_name=?",
        (table,),
    ).fetchone()
    if not geom:
        raise RuntimeError(f"GeoPackage feature layer {table!r} has no geometry column")
    return table, str(geom[0]), int(geom[1])


def _safe_identifier(value: str) -> str:
    if not value.replace("_", "").isalnum():
        raise ValueError(f"Unsafe GeoPackage identifier: {value!r}")
    return '"' + value + '"'


def _tile_url(attributes: dict[str, Any]) -> str:
    for key, value in attributes.items():
        if isinstance(value, str):
            candidate = value.strip()
            parsed = urlsplit(candidate)
            if (
                parsed.scheme == "https"
                and parsed.hostname == "noaa-nos-coastal-lidar-pds.s3.amazonaws.com"
                and parsed.path.lower().endswith((".laz", ".copc.laz"))
            ):
                return candidate
    filename = None
    for value in attributes.values():
        if isinstance(value, str):
            text = value.strip()
            if text.lower().endswith((".laz", ".copc.laz")) and "/" not in text:
                filename = text
                break
    if filename:
        return DATASET_ROOT + filename
    raise RuntimeError(f"No direct NOAA LAZ URL or filename found in tile attributes: {attributes}")


def select_tile(
    gpkg_path: Path,
    *,
    target_lonlat: tuple[float, float] = TARGET,
    max_distance_m: float = 2000.0,
) -> dict[str, Any]:
    connection = sqlite3.connect(str(gpkg_path))
    connection.row_factory = sqlite3.Row
    try:
        table, geom_col, srs_id = _layer_info(connection)
        srs_row = connection.execute(
            "SELECT organization, organization_coordsys_id, definition "
            "FROM gpkg_spatial_ref_sys WHERE srs_id=?",
            (srs_id,),
        ).fetchone()
        if not srs_row:
            raise RuntimeError(f"GeoPackage has no CRS definition for srs_id={srs_id}")
        organization = str(srs_row["organization"])
        epsg = int(srs_row["organization_coordsys_id"])
        if organization.upper() != "EPSG" or epsg <= 0:
            definition = str(srs_row["definition"])
            source_crs = CRS.from_wkt(definition) if "GEOGCS" in definition or "PROJCS" in definition else CRS.from_user_input(definition)
        else:
            source_crs = CRS.from_epsg(epsg)
        if not source_crs.is_projected:
            raise RuntimeError(f"Tile index CRS must be projected, got {source_crs.name}")
        axes = [axis.unit_name.lower() for axis in source_crs.axis_info[:2]]
        if len(axes) != 2 or any(
            unit not in ("metre", "meter", "metres", "meters") for unit in axes
        ):
            raise RuntimeError(f"Tile index horizontal units must be metres, got {axes}")

        transformer = Transformer.from_crs(4326, source_crs, always_xy=True)
        target_x, target_y = transformer.transform(*target_lonlat)
        target_point = Point(target_x, target_y)

        columns = [row["name"] for row in connection.execute(
            f"PRAGMA table_info({_safe_identifier(table)})"
        )]
        if geom_col not in columns:
            raise RuntimeError(f"Geometry field {geom_col!r} not present in layer columns")
        query_cols = ", ".join(_safe_identifier(name) for name in columns)
        query = f"SELECT {query_cols} FROM {_safe_identifier(table)}"
        records = []
        for row in connection.execute(query):
            raw = row[geom_col]
            if raw is None:
                continue
            geometry = wkb.loads(_gpkg_blob_to_wkb(bytes(raw)))
            if geometry.is_empty:
                continue
            attributes = {
                key: (value.item() if hasattr(value, "item") else value)
                for key, value in dict(row).items() if key != geom_col
            }
            distance = float(geometry.distance(target_point))
            contains = bool(geometry.covers(target_point))
            records.append({
                "attributes": attributes,
                "geometry": geometry,
                "distance_m": distance,
                "contains_target": contains,
            })
        if not records:
            raise RuntimeError("NOAA GeoPackage tile index contains no valid geometries")
        records.sort(key=lambda item: (
            0 if item["contains_target"] else 1,
            item["distance_m"],
        ))
        chosen = records[0]
        if chosen["distance_m"] > max_distance_m:
            raise RuntimeError(
                f"Nearest point-cloud tile is {chosen['distance_m']:.1f} m from "
                f"target; limit is {max_distance_m:.1f} m"
            )
        url = _tile_url(chosen["attributes"])
        filename = urlsplit(url).path.rsplit("/", 1)[-1]
        geom = chosen["geometry"]
        centroid = geom.representative_point()
        to_wgs84 = Transformer.from_crs(source_crs, 4326, always_xy=True)
        centroid_lon, centroid_lat = to_wgs84.transform(centroid.x, centroid.y)
        xmin, ymin, xmax, ymax = geom.bounds
        bbox_sw = to_wgs84.transform(xmin, ymin)
        bbox_ne = to_wgs84.transform(xmax, ymax)
        return {
            "selected_url": url,
            "filename": filename,
            "tile_attributes": chosen["attributes"],
            "tile_index_srs_id": srs_id,
            "tile_index_crs_name": source_crs.name,
            "tile_index_epsg": epsg if organization.upper() == "EPSG" else None,
            "target_lonlat": list(target_lonlat),
            "target_xy_in_index_crs_m": [target_x, target_y],
            "tile_contains_target": chosen["contains_target"],
            "tile_distance_to_target_m": chosen["distance_m"],
            "tile_representative_point_wgs84": [centroid_lon, centroid_lat],
            "processing_center_wgs84": [centroid_lon, centroid_lat],
            "tile_bbox_wgs84": [bbox_sw[0], bbox_sw[1], bbox_ne[0], bbox_ne[1]],
            "indexed_tile_count": len(records),
        }
    finally:
        connection.close()


def discover(output_dir: Path, max_distance_m: float = 2000.0) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    index_path = output_dir / "tileindex_wa2014_glacier_peak_m9042.gpkg"
    index_provenance = _download(INDEX_URL, index_path)
    tile = select_tile(index_path, max_distance_m=max_distance_m)
    url = tile["selected_url"]
    filename = tile["filename"]
    manifest = [{
        "dataset": "USGS Glacier Peak 2014–2015 LiDAR (NOAA Coast PDS mirror)",
        "version": "wa2014_glacier_peak_m9042 / NAVD88 GEOID18",
        "url": url,
        "path": "glacier_peak/" + filename,
    }]
    (output_dir / "dataset_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    result = {
        "classification": "REAL_LIDAR_MOUNTAIN_DATA_SELECTION",
        "dataset": "2014–2015 USGS Glacier Peak, Washington LiDAR",
        "dataset_id": DATASET_ID,
        "source_catalog": "NOAA Office for Coastal Management Coast PDS",
        "source_dataset_url": "https://www.fisheries.noaa.gov/inport/item/58960",
        "source_landing_page": "https://www.usgs.gov/data/high-resolution-digital-elevation-dataset-glacier-peak-and-vicinity-washington-based-lidar",
        "source_tile_index_url": INDEX_URL,
        "source_tile_index_provenance": index_provenance,
        "source_technical_report_url": USGS_TECHNICAL_REPORT_URL,
        "target": {
            "name": "Glacier Peak, Washington",
            "longitude": TARGET[0],
            "latitude": TARGET[1],
            "coordinate_order": "longitude_latitude",
            "max_tile_distance_m": max_distance_m,
        },
        "processing_center_wgs84": tile["processing_center_wgs84"],
        "selected_tile": tile,
        "usgs_workunit_metadata": {
            "workunit": DATASET_ID,
            "project": "Glacier_Peak_WA_QL1_LiDAR",
            "ql": "QL 1 (USGS project designation)",
            "horiz_crs": None,
            "horizontal_crs_name": "NAD83(CORS96) / UTM Zone 10N",
            "vert_crs": "5703",
            "geoid": "GEOID18",
            "horizontal_reference": "NAD83(CORS96) / UTM Zone 10N, metres",
            "vertical_reference": "NAVD88 using GEOID18, metres",
            "source": "NOAA Coast PDS metadata for USGS Glacier Peak LiDAR",
            "lpc_link": DATASET_ROOT,
        },
        "raw_point_cloud_url": url,
        "raw_filename": filename,
        "raw_relative_path": "glacier_peak/" + filename,
        "manifest_path": "dataset_manifest.json",
        "interpretation": (
            "The selected LAZ tile is chosen by its official GeoPackage footprint "
            "covering the Glacier Peak summit coordinates. This is real airborne "
            "LiDAR point-cloud geometry, not a synthetic scene or DEM-only proxy."
        ),
    }
    (output_dir / "selection.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "feature_count": tile["indexed_tile_count"],
        "selected_filename": filename,
        "tile_contains_target": tile["tile_contains_target"],
        "tile_distance_to_target_m": tile["tile_distance_to_target_m"],
        "raw_point_cloud_url": url,
        "tile_index_sha256": index_provenance["sha256"],
    }, ensure_ascii=False, indent=2), flush=True)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--max-distance-m", type=float, default=2000.0)
    args = parser.parse_args()
    discover(args.output_dir, args.max_distance_m)


if __name__ == "__main__":
    main()
