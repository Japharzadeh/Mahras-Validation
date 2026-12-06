from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import zipfile

import requests

TITLE = "FHC Twin-Plant Photovoltaic Anomaly Detection Dataset"
RECORD_CANDIDATES = ("18979877", "18979876")
BASE = "https://zenodo.org"
HEADERS = {"User-Agent": "Mahras-Solar-Validation/1.0 (reproducible research)"}
REQUIRED_FILES = ("train.csv", "test.csv")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def request_json(url: str) -> dict[str, Any] | None:
    try:
        response = requests.get(url, headers=HEADERS, timeout=(20, 90))
        if response.ok:
            payload = response.json()
            if isinstance(payload, dict):
                return payload
    except (requests.RequestException, ValueError):
        return None
    return None


def resolve_record() -> tuple[str, dict[str, Any]]:
    errors: list[str] = []
    for record_id in RECORD_CANDIDATES:
        payload = request_json(f"{BASE}/api/records/{record_id}")
        if not payload:
            errors.append(f"{record_id}: no valid JSON metadata response")
            continue
        metadata = payload.get("metadata") or {}
        title = str(metadata.get("title") or payload.get("title") or "")
        if TITLE.casefold() in title.casefold():
            return record_id, payload
        errors.append(f"{record_id}: record title mismatch ({title!r})")
    raise RuntimeError(
        "Could not resolve the public FHC Zenodo record. " + "; ".join(errors)
        + ". The NIAID catalogue lists concept DOI 10.5281/zenodo.18979876 "
        "but points to record 18979877; the accompanying paper also cites 18979877."
    )


def download_url(url: str, destination: Path, attempts: int = 4) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        destination.unlink(missing_ok=True)
        try:
            with requests.get(url, headers=HEADERS, stream=True, timeout=(30, 180)) as response:
                response.raise_for_status()
                with destination.open("wb") as stream:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            stream.write(chunk)
            if destination.stat().st_size == 0:
                raise RuntimeError(f"Downloaded empty file from {url}")
            return
        except (requests.RequestException, OSError, RuntimeError) as exc:
            last_error = exc
            destination.unlink(missing_ok=True)
            if attempt < attempts:
                import time
                time.sleep(min(2 ** (attempt - 1), 8))
    raise RuntimeError(
        f"Download failed after {attempts} attempts: {url}; last error: {last_error}"
    )


def safe_extract_csvs(archive_path: Path, raw_dir: Path) -> list[Path]:
    extracted: list[Path] = []
    if not zipfile.is_zipfile(archive_path):
        return extracted
    with zipfile.ZipFile(archive_path) as archive:
        for member in archive.infolist():
            name = Path(member.filename).name
            if name not in REQUIRED_FILES or member.is_dir():
                continue
            target = raw_dir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("wb") as output:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
            extracted.append(target)
    return extracted


def download_dataset(output_dir: Path) -> dict[str, Any]:
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    record_id, record = resolve_record()
    metadata = record.get("metadata") or {}
    (raw_dir / "zenodo_record.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    entries = record.get("files") or []
    downloaded: dict[str, Path] = {}
    file_manifest: dict[str, dict[str, Any]] = {}
    for entry in entries:
        name = Path(str(entry.get("key") or entry.get("filename") or "")).name
        if name not in REQUIRED_FILES:
            continue
        links = entry.get("links") or {}
        url = links.get("self") or links.get("download")
        if not url:
            continue
        target = raw_dir / name
        try:
            download_url(str(url), target)
        except Exception as exc:  # noqa: BLE001
            print(f"Direct download failed for {name}; will try Zenodo archive fallback: {exc}")
            continue
        downloaded[name] = target
        file_manifest[name] = {
            "source_url": str(url), "size_bytes": target.stat().st_size,
            "sha256": sha256_file(target), "zenodo_checksum": entry.get("checksum"),
        }

    if set(downloaded) != set(REQUIRED_FILES):
        archive_urls = [
            f"{BASE}/api/records/{record_id}/files-archive",
            f"{BASE}/records/{record_id}/files-archive",
        ]
        archive_error = None
        for archive_url in archive_urls:
            archive_path = raw_dir / "zenodo_files_archive.zip"
            try:
                download_url(archive_url, archive_path)
                for path in safe_extract_csvs(archive_path, raw_dir):
                    downloaded[path.name] = path
                    file_manifest[path.name] = {
                        "source_url": archive_url, "size_bytes": path.stat().st_size,
                        "sha256": sha256_file(path), "zenodo_checksum": None,
                    }
                if set(downloaded) == set(REQUIRED_FILES):
                    break
            except Exception as exc:  # noqa: BLE001
                archive_error = str(exc)
            finally:
                archive_path.unlink(missing_ok=True)
        if set(downloaded) != set(REQUIRED_FILES):
            raise RuntimeError(
                "Zenodo metadata was resolved but train.csv/test.csv could not both "
                f"be downloaded. Found: {sorted(downloaded)}. "
                f"Last archive error: {archive_error or 'archive did not contain both CSV files'}"
            )

    license_value = metadata.get("license")
    if isinstance(license_value, dict):
        license_value = license_value.get("id")
    manifest = {
        "dataset_title": metadata.get("title", TITLE),
        "record_id": record_id,
        "concept_doi_from_catalogue": "10.5281/zenodo.18979876",
        "record_doi": metadata.get("doi"),
        "record_url": f"{BASE}/records/{record_id}",
        "license": license_value,
        "publication_date": metadata.get("publication_date"),
        "creators": metadata.get("creators", []),
        "description": metadata.get("description"),
        "downloaded_files": file_manifest,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "raw_data_policy": "Original CSV files are preserved byte-for-byte; no resampling or row filtering is applied to raw files.",
    }
    (raw_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Download the public FHC PV dataset.")
    parser.add_argument("--output-dir", type=Path, default=Path("validations/solar_shadow_fhc/data"))
    args = parser.parse_args()
    manifest = download_dataset(args.output_dir)
    print(json.dumps({"record_id": manifest["record_id"], "files": manifest["downloaded_files"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
