"""Run with: python3 -m unittest discover -s scripts/updater -p 'test_*.py'"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import index


class TagToVersion(unittest.TestCase):
    def test_strips_prefix(self):
        self.assertEqual(index.tag_to_version("v0.4.0", "v"), "0.4.0")

    def test_rejects_other_prefix(self):
        with self.assertRaises(ValueError):
            index.tag_to_version("release-0.4.0", "v")


class GotHash(unittest.TestCase):
    def test_reads_hash_from_hash_mismatch(self):
        stderr = (
            "error: hash mismatch in fixed-output derivation '/nix/store/x.drv':\n"
            "         specified: sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\n"
            "            got:    sha256-vCs+HvxbNKkNvufZDkBqKwj49AMQGi0evr75cUKpUfk=\n"
        )
        match = index.GOT_HASH.search(stderr)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "sha256-vCs+HvxbNKkNvufZDkBqKwj49AMQGi0evr75cUKpUfk=")


class Update(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        pkg = Path(self.tmp.name) / "pkgs" / "demo"
        pkg.mkdir(parents=True)
        self.data = {
            "version": "1.0.0",
            "source": {
                "type": "github-release",
                "owner": "o",
                "repo": "r",
                "tagPrefix": "v",
                "hash": "sha256-old=",
            },
            "pnpmDepsHash": "sha256-old=",
        }
        (pkg / "version.json").write_text(json.dumps(self.data))
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_current_version_is_reported_and_not_written(self):
        with mock.patch.object(index, "latest_tag", return_value="v1.0.0"):
            self.assertTrue(index.update("demo", check_only=True))
        self.assertEqual(index.load("demo"), self.data)

    def test_newer_release_is_reported_in_check_mode_without_writing(self):
        with mock.patch.object(index, "latest_tag", return_value="v1.1.0"):
            self.assertFalse(index.update("demo", check_only=True))
        self.assertEqual(index.load("demo"), self.data)


if __name__ == "__main__":
    unittest.main()
