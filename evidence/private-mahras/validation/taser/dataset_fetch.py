"""Reproducible, dependency-free downloader for public TASER validation assets.

This utility does not discover datasets or bypass gated access. It downloads
only explicit HTTPS URLs supplied by a user-curated manifest, verifies an
optional expected SHA-256/size, uses atomic replacement, retries transient
failures, and records provenance metadata beside each asset.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _load_metadata(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def download_asset(
    url: str,
    destination: str | Path,
    *,
    expected_sha256: str | None = None,
    expected_size: int | None = None,
    dataset: str = "unspecified",
    version: str | None = None,
    timeout: float = 60.0,
    retries: int = 8,
    retry_delay: float = 3.0,
    chunk_size: int = 1024 * 1024,
    force: bool = False,
) -> dict[str, Any]:
    """Download one HTTPS asset with checksum, atomic write, retry, and cache.

    A pre-existing file is reused only when its checksum agrees with the
    supplied expected checksum or with a sidecar metadata record for the same
    URL. Existing unverified files are never silently overwritten.
    """
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ValueError("Only explicit HTTPS source URLs are supported")
    if not isinstance(dataset, str) or not dataset.strip():
        raise ValueError("dataset must be a non-empty label")
    if expected_sha256 is not None:
        expected_sha256 = expected_sha256.lower().strip()
        if len(expected_sha256) != 64 or any(c not in "0123456789abcdef" for c in expected_sha256):
            raise ValueError("expected_sha256 must be a 64-character hexadecimal digest")
    if expected_size is not None and (isinstance(expected_size, bool) or expected_size < 0):
        raise ValueError("expected_size must be a non-negative integer")
    if timeout <= 0 or retries < 1 or retry_delay < 0 or chunk_size < 1:
        raise ValueError("timeout, retries, retry_delay, and chunk_size are invalid")

    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    metadata_path = target.with_name(target.name + ".metadata.json")

    if target.exists() and not force:
        actual_hash = sha256_file(target)
        metadata = _load_metadata(metadata_path)
        expected_match = expected_sha256 is not None and actual_hash == expected_sha256
        metadata_match = (
            metadata is not None
            and metadata.get("source_url") == url
            and metadata.get("sha256") == actual_hash
            and metadata.get("file_size_bytes") == target.stat().st_size
        )
        size_match = expected_size is None or target.stat().st_size == expected_size
        if size_match and (expected_match or metadata_match):
            return {
                "status": "cached",
                "path": str(target),
                "file_size_bytes": target.stat().st_size,
                "sha256": actual_hash,
                "metadata_path": str(metadata_path),
            }
        raise FileExistsError(
            f"Existing file is not verifiably identical to {url}: {target}. "
            "Use force=True only when replacement is intended."
        )

    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        temporary_path: Path | None = None
        try:
            fd, temporary_name = tempfile.mkstemp(
                prefix=target.name + ".", suffix=".part", dir=str(target.parent)
            )
            os.close(fd)
            temporary_path = Path(temporary_name)

            request = Request(
                url,
                headers={
                    "User-Agent": "Mahras-TASER-validation/1.0",
                    "Accept-Encoding": "identity",
                },
            )
            digest = hashlib.sha256()
            byte_count = 0
            with urlopen(request, timeout=timeout) as response, temporary_path.open("wb") as output:
                status = getattr(response, "status", 200)
                if status < 200 or status >= 300:
                    raise URLError(f"Unexpected HTTP status: {status}")
                content_length = response.headers.get("Content-Length")
                advertised_size = int(content_length) if content_length else None
                while True:
                    block = response.read(chunk_size)
                    if not block:
                        break
                    output.write(block)
                    digest.update(block)
                    byte_count += len(block)
                output.flush()
                os.fsync(output.fileno())

            checksum = digest.hexdigest()
            if advertised_size is not None and byte_count != advertised_size:
                raise IOError(
                    f"Truncated response: received {byte_count} bytes, "
                    f"server advertised {advertised_size}"
                )
            if expected_size is not None and byte_count != expected_size:
                raise IOError(
                    f"Unexpected size: received {byte_count}, expected {expected_size}"
                )
            if expected_sha256 is not None and checksum != expected_sha256:
                raise IOError(
                    f"SHA-256 mismatch: received {checksum}, expected {expected_sha256}"
                )

            os.replace(temporary_path, target)
            metadata = {
                "dataset": dataset,
                "version": version,
                "source_url": url,
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "file_name": target.name,
                "file_size_bytes": byte_count,
                "sha256": checksum,
                "http_status": status,
                "integrity": "sha256-verified" if expected_sha256 else "sha256-recorded",
            }
            metadata_temp = metadata_path.with_name(metadata_path.name + ".tmp")
            metadata_temp.write_text(
                json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            os.replace(metadata_temp, metadata_path)
            return {
                "status": "downloaded",
                "path": str(target),
                "file_size_bytes": byte_count,
                "sha256": checksum,
                "metadata_path": str(metadata_path),
            }
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            last_error = exc
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            if attempt < retries:
                delay = min(retry_delay * (2 ** (attempt - 1)), 120.0)
                retry_after = None
                if isinstance(exc, HTTPError):
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                if retry_after:
                    try:
                        delay = max(delay, min(float(retry_after), 300.0))
                    except (TypeError, ValueError):
                        pass
                print(
                    f"[RETRY] {dataset} attempt {attempt}/{retries} failed: {exc}; "
                    f"retrying in {delay:.1f}s",
                    flush=True,
                )
                time.sleep(delay)

    raise RuntimeError(f"Failed to download {url} after {retries} attempts: {last_error}") from last_error


def download_manifest(
    manifest_path: str | Path,
    destination_root: str | Path,
    *,
    retries: int = 8,
    retry_delay: float = 3.0,
) -> list[dict[str, Any]]:
    """Download a JSON array of {url, path, dataset?, version?, sha256?, size?} assets."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if not isinstance(manifest, list):
        raise ValueError("Dataset manifest must be a JSON array")
    root = Path(destination_root)
    results = []
    for item in manifest:
        if not isinstance(item, dict) or not item.get("url") or not item.get("path"):
            raise ValueError("Each manifest item needs non-empty url and path")
        relative = Path(str(item["path"]))
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Manifest path must remain inside destination_root")
        results.append(download_asset(
            item["url"],
            root / relative,
            expected_sha256=item.get("sha256"),
            expected_size=item.get("size"),
            dataset=item.get("dataset", "unspecified"),
            version=item.get("version"),
            retries=int(item.get("retries", retries)),
            retry_delay=float(item.get("retry_delay", retry_delay)),
        ))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="JSON array of explicit asset URLs")
    parser.add_argument("--output-dir", default="validation/taser/datasets/raw")
    parser.add_argument("--retries", type=int, default=8)
    parser.add_argument("--retry-delay", type=float, default=3.0)
    args = parser.parse_args()
    results = download_manifest(
        args.manifest, args.output_dir,
        retries=args.retries, retry_delay=args.retry_delay,
    )
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
