from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError

from validation.taser.dataset_fetch import download_asset, download_manifest


class _FakeResponse:
    def __init__(self, payload: bytes, status: int = 200):
        self._stream = io.BytesIO(payload)
        self.status = status
        self.headers = {"Content-Length": str(len(payload))}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size=-1):
        return self._stream.read(size)


class TASERDatasetFetcherTests(unittest.TestCase):
    def setUp(self):
        self.payload = b"example lidar asset\x00\x01"
        self.sha256 = hashlib.sha256(self.payload).hexdigest()
        self.url = "https://example.test/asset.laz"

    @patch("validation.taser.dataset_fetch.urlopen")
    def test_download_writes_asset_and_provenance_metadata(self, urlopen_mock):
        urlopen_mock.return_value = _FakeResponse(self.payload)
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "sample.laz"
            result = download_asset(
                self.url, destination, expected_sha256=self.sha256,
                expected_size=len(self.payload), dataset="unit-test", version="v1",
            )
            self.assertEqual(result["status"], "downloaded")
            self.assertEqual(destination.read_bytes(), self.payload)
            metadata = json.loads(
                destination.with_name(destination.name + ".metadata.json").read_text()
            )
            self.assertEqual(metadata["source_url"], self.url)
            self.assertEqual(metadata["sha256"], self.sha256)
            self.assertEqual(metadata["dataset"], "unit-test")
            self.assertEqual(metadata["version"], "v1")

    @patch("validation.taser.dataset_fetch.urlopen")
    def test_verified_asset_is_reused_without_network_request(self, urlopen_mock):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "sample.laz"
            urlopen_mock.return_value = _FakeResponse(self.payload)
            first = download_asset(self.url, destination, expected_sha256=self.sha256)
            self.assertEqual(first["status"], "downloaded")
            urlopen_mock.reset_mock()
            result = download_asset(self.url, destination, expected_sha256=self.sha256)
            self.assertEqual(result["status"], "cached")
            urlopen_mock.assert_not_called()

    @patch("validation.taser.dataset_fetch.time.sleep")
    @patch("validation.taser.dataset_fetch.urlopen")
    def test_transient_network_failure_is_retried(self, urlopen_mock, _sleep_mock):
        urlopen_mock.side_effect = [URLError("temporary"), _FakeResponse(self.payload)]
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "sample.laz"
            result = download_asset(
                self.url, destination, expected_sha256=self.sha256, retries=2,
            )
            self.assertEqual(result["status"], "downloaded")
            self.assertEqual(urlopen_mock.call_count, 2)

    @patch("validation.taser.dataset_fetch.urlopen")
    def test_checksum_mismatch_never_commits_partial_file(self, urlopen_mock):
        urlopen_mock.return_value = _FakeResponse(self.payload)
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "sample.laz"
            with self.assertRaises(RuntimeError):
                download_asset(
                    self.url, destination, expected_sha256="0" * 64, retries=1,
                )
            self.assertFalse(destination.exists())
            self.assertFalse(list(Path(directory).glob("*.part")))

    @patch("validation.taser.dataset_fetch.time.sleep")
    @patch("validation.taser.dataset_fetch.urlopen")
    def test_rate_limit_retry_after_is_respected(self, urlopen_mock, sleep_mock):
        headers = {"Retry-After": "7"}
        rate_limit = __import__("urllib.error", fromlist=["HTTPError"]).HTTPError(
            self.url, 429, "Too Many Requests", headers, None
        )
        urlopen_mock.side_effect = [rate_limit, _FakeResponse(self.payload)]
        with tempfile.TemporaryDirectory() as directory:
            result = download_asset(
                self.url, Path(directory) / "rate_limited.laz",
                expected_sha256=self.sha256, retries=2, retry_delay=1.0,
            )
            self.assertEqual(result["status"], "downloaded")
            sleep_mock.assert_called_once_with(7.0)

    def test_http_and_unverified_existing_file_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                download_asset("http://example.test/asset", Path(directory) / "x")
            destination = Path(directory) / "existing.bin"
            destination.write_bytes(b"unknown")
            with self.assertRaises(FileExistsError):
                download_asset(self.url, destination)

    def test_manifest_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            manifest.write_text(json.dumps([{
                "url": self.url, "path": "../escape.laz",
            }]))
            with self.assertRaises(ValueError):
                download_manifest(manifest, Path(directory) / "output")


if __name__ == "__main__":
    unittest.main()
