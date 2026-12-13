"""Discover a real 3DEP LAZ tile around Kings Peak from public catalogues.

The script uses the WIFIRE tile-footprint resource registered for
UT_WestEast_3_B22, then cross-checks the USGS 3DEP Work Unit metadata.
It writes a one-file manifest consumed by the existing checksum downloader.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys
from typing import Any
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit
from urllib.error import HTTPError
from urllib.request import Request, urlopen

RESOURCE_ID = "6d1c228d-5121-46a3-9589-ebf200e2b9ba"
RESOURCE_SHOW = "https://wifire-data.sdsc.edu/api/3/action/resource_show"
USGS_QUERY = (
    "https://index.nationalmap.gov/arcgis/rest/services/"
    "3DEPElevationIndex/MapServer/24/query"
)
DEFAULT_TARGET = (-110.3728151, 40.7763818)  # lon, lat — Kings Peak, Utah
WORKUNIT = "UT_WestEast_3_B22"


def _get_json(url: str, timeout: float = 60.0) -> dict[str, Any]:
    request = Request(
        url,
        headers={
            "User-Agent": "Mahras-TASER-RealGeometry/1.0",
            "Accept": "application/json, application/geo+json, */*",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        if not 200 <= int(getattr(response, "status", 200)) < 300:
            raise RuntimeError(f"HTTP {response.status} for {url}")
        payload = response.read()
    value = json.loads(payload.decode("utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object from {url}")
    return value


def _distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1 = map(math.radians, a)
    lon2, lat2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2.0) ** 2
    )
    return 6_371_000.0 * 2.0 * math.asin(min(1.0, math.sqrt(h)))


def _coordinate_pairs(value: Any):
    if isinstance(value, (list, tuple)):
        if (
            len(value) >= 2
            and isinstance(value[0], (int, float))
            and isinstance(value[1], (int, float))
        ):
            x, y = float(value[0]), float(value[1])
            if -180.0 <= x <= 180.0 and -90.0 <= y <= 90.0:
                yield (x, y)
            return
        for child in value:
            yield from _coordinate_pairs(child)


def _geometry_bbox(geometry: dict[str, Any] | None) -> tuple[float, float, float, float] | None:
    if not isinstance(geometry, dict):
        return None
    pairs = list(_coordinate_pairs(geometry.get("coordinates")))
    if not pairs:
        return None
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    return min(xs), min(ys), max(xs), max(ys)


def _point_in_ring(point: tuple[float, float], ring: list[Any]) -> bool:
    x, y = point
    pairs = [
        (float(item[0]), float(item[1]))
        for item in ring
        if isinstance(item, (list, tuple)) and len(item) >= 2
        and isinstance(item[0], (int, float)) and isinstance(item[1], (int, float))
    ]
    if len(pairs) < 3:
        return False
    inside = False
    j = len(pairs) - 1
    for i, (xi, yi) in enumerate(pairs):
        xj, yj = pairs[j]
        intersects = ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-300) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def _point_in_geometry(point: tuple[float, float], geometry: dict[str, Any] | None) -> bool:
    if not isinstance(geometry, dict):
        return False
    kind = geometry.get("type")
    coords = geometry.get("coordinates")
    if kind == "Polygon" and isinstance(coords, list) and coords:
        if not _point_in_ring(point, coords[0]):
            return False
        return not any(_point_in_ring(point, ring) for ring in coords[1:])
    if kind == "MultiPolygon" and isinstance(coords, list):
        return any(
            _point_in_geometry(point, {"type": "Polygon", "coordinates": polygon})
            for polygon in coords
        )
    return False


def _all_strings(value: Any):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for nested in value.values():
            yield from _all_strings(nested)
    elif isinstance(value, (list, tuple)):
        for nested in value:
            yield from _all_strings(nested)


def _extract_laz_urls(properties: Any, base_url: str) -> list[str]:
    found: set[str] = set()
    for value in _all_strings(properties):
        candidates = re.findall(r"https?://[^\s<>\"']+", value)
        if not candidates and value.lower().endswith(".laz"):
            candidates = [urljoin(base_url, value)]
        for candidate in candidates:
            candidate = candidate.rstrip("),.;]")
            parsed = urlsplit(candidate)
            if parsed.scheme.lower() != "https":
                continue
            if ".laz" not in parsed.path.lower():
                continue
            host = (parsed.hostname or "").lower()
            allowed = (
                host == "rockyweb.usgs.gov"
                or host == "prd-tnm.s3.amazonaws.com"
                or host.endswith(".amazonaws.com")
            )
            if allowed:
                found.add(candidate)
    return sorted(found)


def select_laz_feature(
    geojson: dict[str, Any],
    target_lonlat: tuple[float, float] = DEFAULT_TARGET,
    max_distance_m: float = 3000.0,
    base_url: str = "https://wifire-data.sdsc.edu/",
) -> dict[str, Any]:
    features = geojson.get("features")
    if not isinstance(features, list) or not features:
        raise ValueError("The WIFIRE GeoJSON contains no features")
    candidates = []
    for index, feature in enumerate(features):
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties") or {}
        geometry = feature.get("geometry")
        bbox = _geometry_bbox(geometry)
        urls = _extract_laz_urls(props, base_url)
        if not urls:
            # Some feature exports put download fields alongside properties.
            urls = _extract_laz_urls(feature, base_url)
        if not urls:
            continue
        if bbox is None:
            distance = float("inf")
            centre = None
            contains = False
        else:
            xmin, ymin, xmax, ymax = bbox
            centre = ((xmin + xmax) / 2.0, (ymin + ymax) / 2.0)
            distance = _distance_m(centre, target_lonlat)
            contains = _point_in_geometry(target_lonlat, geometry)
        candidates.append({
            "feature_index": index,
            "properties": props,
            "bbox_wgs84": list(bbox) if bbox else None,
            "centroid_wgs84": list(centre) if centre else None,
            "distance_to_target_m": distance,
            "contains_target": contains,
            "urls": urls,
        })

    if not candidates:
        sample = [
            sorted((geojson.get("features") or [{}])[i].get("properties", {}).keys())
            for i in range(min(3, len(geojson.get("features") or [])))
        ]
        raise RuntimeError(
            "No direct LAZ links were discovered in the WIFIRE tile-footprint GeoJSON. "
            f"Feature count={len(features)}; sample property keys={sample}"
        )

    candidates.sort(key=lambda item: (
        0 if item["contains_target"] else 1,
        item["distance_to_target_m"],
    ))
    chosen = candidates[0]
    if chosen["distance_to_target_m"] > max_distance_m:
        raise RuntimeError(
            "Nearest LAZ tile is too far from the mountainous target: "
            f"{chosen['distance_to_target_m']:.1f} m > {max_distance_m:.1f} m"
        )
    if not chosen["urls"]:
        raise RuntimeError("Selected feature has no LAZ URLs")

    chosen["selected_url"] = chosen["urls"][0]
    return chosen


def usgs_rockyweb_casecorrect_url(rockyweb_url: str) -> str:
    """Canonicalize the case-sensitive LPC path using the public USGS directory."""
    parsed = urlsplit(rockyweb_url)
    prefix = "/vdelivery/Datasets/Staged/Elevation/"
    if parsed.hostname != "rockyweb.usgs.gov" or not parsed.path.startswith(prefix):
        raise ValueError(f"Not a USGS Rockyweb staged-elevation URL: {rockyweb_url!r}")
    relative = parsed.path[len(prefix):]
    relative = relative.replace("/Projects/", "/projects/")
    return urlunsplit((
        "https", "rockyweb.usgs.gov", prefix + relative, parsed.query, parsed.fragment
    ))


def usgs_cloud_browse_mirror_url(rockyweb_url: str) -> str:
    """Map a case-correct USGS Rockyweb LPC URL to Cloud Browse S3."""
    corrected = urlsplit(usgs_rockyweb_casecorrect_url(rockyweb_url))
    prefix = "/vdelivery/Datasets/Staged/Elevation/"
    relative = corrected.path[len(prefix):]
    return urlunsplit((
        "https", "prd-tnm.s3.amazonaws.com",
        "/StagedProducts/Elevation/" + relative, "", ""
    ))


def resolve_usable_download_url(rockyweb_url: str, timeout: float = 20.0) -> tuple[str, list[dict[str, Any]]]:
    """Probe S3 mirror and both case-correct/original Rockyweb links with HTTP HEAD."""
    corrected_rockyweb = usgs_rockyweb_casecorrect_url(rockyweb_url)
    candidates = [
        usgs_cloud_browse_mirror_url(corrected_rockyweb),
        corrected_rockyweb,
        rockyweb_url,
    ]
    checks: list[dict[str, Any]] = []
    for candidate in dict.fromkeys(candidates):
        try:
            request = Request(
                candidate,
                method="HEAD",
                headers={"User-Agent": "Mahras-TASER-RealGeometry/1.0"},
            )
            with urlopen(request, timeout=timeout) as response:
                status = int(getattr(response, "status", 200))
                size = response.headers.get("Content-Length")
                if 200 <= status < 300 and size and int(size) > 1024:
                    checks.append({
                        "url": candidate, "status": status,
                        "content_length": int(size), "usable": True,
                    })
                    return candidate, checks
                checks.append({
                    "url": candidate, "status": status,
                    "content_length": int(size) if size else None,
                    "usable": False,
                })
        except HTTPError as exc:
            checks.append({
                "url": candidate,
                "status": int(exc.code),
                "usable": False,
                "retryable": int(exc.code) == 429 or int(exc.code) >= 500,
                "error": f"HTTPError: {exc}",
            })
            if int(exc.code) == 429 or int(exc.code) >= 500:
                # The origin exists but is temporarily rate-limited/unavailable.
                # Hand it to the checksum downloader, which now uses long,
                # exponential backoff and the Retry-After header.
                return candidate, checks
        except Exception as exc:
            checks.append({
                "url": candidate, "usable": False,
                "error": f"{type(exc).__name__}: {exc}",
            })
    raise RuntimeError(
        "No USGS Cloud Browse/Rockyweb URL passed the HEAD availability check: "
        + json.dumps(checks, ensure_ascii=False)
    )


def query_usgs_workunit() -> dict[str, Any] | None:
    """Return official WESM attributes when the point-cloud index has a match."""
    fields = (
        "workunit,project,ql,spec,p_method,dem_gsd_meters,horiz_crs,"
        "vert_crs,geoid,lpc_link,metadata_link"
    )
    where_values = (
        f"workunit='{WORKUNIT}'",
        "project='UT_WestEast_B22'",
    )
    for where in where_values:
        params = {
            "where": where,
            "outFields": fields,
            "returnGeometry": "false",
            "returnDistinctValues": "false",
            "f": "json",
        }
        from urllib.parse import urlencode
        url = USGS_QUERY + "?" + urlencode(params)
        try:
            response = _get_json(url)
        except Exception:
            continue
        features = response.get("features") or []
        if features:
            attributes = features[0].get("attributes") or {}
            return attributes
    return None


def publicize_ckan_resource_url(value: str) -> str:
    """Replace CKAN's container-internal localhost origin with its public origin."""
    parsed = urlsplit(value)
    host = (parsed.hostname or "").lower()
    if host in ("localhost", "127.0.0.1", "0.0.0.0"):
        return urlunsplit((
            "https", "wifire-data.sdsc.edu", parsed.path, parsed.query, parsed.fragment
        ))
    if parsed.scheme.lower() == "https" and host == "wifire-data.sdsc.edu":
        return value
    raise ValueError(f"Untrusted or non-HTTPS WIFIRE resource URL: {value!r}")


def discover(output_dir: Path, max_distance_m: float = 3000.0) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    resource_info = _get_json(
        RESOURCE_SHOW + "?id=" + quote(RESOURCE_ID, safe="")
    )
    if not resource_info.get("success"):
        raise RuntimeError(f"WIFIRE resource_show failed: {resource_info}")
    resource = resource_info.get("result") or {}
    raw_resource_url = resource.get("url")
    if not isinstance(raw_resource_url, str):
        raise RuntimeError(f"WIFIRE resource has no URL: {resource}")
    try:
        geojson_url = publicize_ckan_resource_url(raw_resource_url)
    except ValueError as exc:
        raise RuntimeError(f"Cannot resolve public WIFIRE resource URL: {exc}") from exc
    geojson = _get_json(geojson_url)
    selection = select_laz_feature(
        geojson, max_distance_m=max_distance_m, base_url=geojson_url
    )
    usgs_metadata = query_usgs_workunit()

    official_source_url = selection["selected_url"]
    url, download_checks = resolve_usable_download_url(official_source_url)
    filename = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
    if not filename.lower().endswith(".laz") or "/" in filename or "\\" in filename:
        raise RuntimeError(f"Unsafe or non-LAZ filename from source: {filename!r}")
    manifest = [{
        "dataset": "USGS 3DEP Lidar Point Cloud",
        "version": WORKUNIT,
        "url": url,
        "path": "usgs_3dep/" + filename,
    }]
    (output_dir / "dataset_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    result = {
        "dataset": WORKUNIT,
        "source_catalog": "WIFIRE Commons tile-footprint GeoJSON",
        "source_resource_id": RESOURCE_ID,
        "source_geojson_url": geojson_url,
        "feature_count": len(geojson.get("features") or []),
        "target": {
            "name": "Kings Peak, Uinta Mountains, Utah",
            "longitude": DEFAULT_TARGET[0],
            "latitude": DEFAULT_TARGET[1],
            "coordinate_order": "longitude_latitude",
            "max_tile_distance_m": max_distance_m,
        },
        "selected_tile": selection,
        "usgs_workunit_metadata": usgs_metadata,
        "raw_point_cloud_url": url,
        "official_rockyweb_source_url": official_source_url,
        "download_url_checks": download_checks,
        "raw_filename": filename,
        "manifest_path": "dataset_manifest.json",
        "interpretation": (
            "This is a candidate tile selected by spatial intersection/nearest "
            "centroid to Kings Peak. It is not considered mountainous validation "
            "until the downloaded class-2 ground grid passes slope and relief "
            "thresholds in run_mountain_scene.py."
        ),
    }
    (output_dir / "selection.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "feature_count": result["feature_count"],
        "selected_filename": filename,
        "selected_centroid_wgs84": selection["centroid_wgs84"],
        "distance_to_target_m": selection["distance_to_target_m"],
        "contains_target": selection["contains_target"],
        "usgs_workunit_metadata": usgs_metadata,
        "raw_point_cloud_url": url,
    }, ensure_ascii=False, indent=2), flush=True)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--max-distance-m", type=float, default=3000.0)
    args = parser.parse_args()
    discover(args.output_dir, args.max_distance_m)


if __name__ == "__main__":
    main()
