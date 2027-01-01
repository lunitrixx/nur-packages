"""Run with: python3 -m unittest discover -s scripts/updater -p 'test_*.py'"""

import base64
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import index

MANIFEST = (
    "ff8912803f51474650ecc8645beaf0e07de2d0b683386c88fcea9a3891e717b1  bitwig_agent-0.10.3-py3-none-any.whl\n"
    "a49e1e0a9c3d7c82c4e1322637ba59ff7d2e8ca582a05e97e5a84eb1acf1e185  BitwigAgent.bwextension\n"
)
EXTENSION_HEX = "a49e1e0a9c3d7c82c4e1322637ba59ff7d2e8ca582a05e97e5a84eb1acf1e185"


def sri(hex_digest: str) -> str:
    return "sha256-" + base64.b64encode(bytes.fromhex(hex_digest)).decode()


class ManifestDigest(unittest.TestCase):
    def test_returns_digest_of_named_file(self):
        self.assertEqual(index.manifest_digest(MANIFEST, "BitwigAgent.bwextension"), EXTENSION_HEX)

    def test_accepts_binary_mode_marker(self):
        manifest = f"{EXTENSION_HEX.upper()} *BitwigAgent.bwextension\n"
        self.assertEqual(index.manifest_digest(manifest, "BitwigAgent.bwextension"), EXTENSION_HEX)

    def test_missing_file_is_rejected(self):
        with self.assertRaises(ValueError):
            index.manifest_digest(MANIFEST, "BitwigAgent.jar")

    def test_duplicate_entry_is_rejected(self):
        with self.assertRaises(ValueError):
            index.manifest_digest(MANIFEST + MANIFEST, "BitwigAgent.bwextension")


class ReleaseAssetHash(unittest.TestCase):
    def test_returns_sri_when_asset_matches_manifest(self):
        with (
            mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(MANIFEST.encode())),
            mock.patch.object(index, "prefetch_hash", return_value=sri(EXTENSION_HEX)),
        ):
            self.assertEqual(index.release_asset_hash("o", "r", "v1", "BitwigAgent.bwextension"), sri(EXTENSION_HEX))

    def test_mismatch_with_manifest_is_rejected(self):
        other = "0" * 64
        with (
            mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(MANIFEST.encode())),
            mock.patch.object(index, "prefetch_hash", return_value=sri(other)),
        ):
            with self.assertRaises(RuntimeError):
                index.release_asset_hash("o", "r", "v1", "BitwigAgent.bwextension")

    def test_checksum_manifest_is_named_by_the_caller(self):
        with (
            mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(MANIFEST.encode())) as urlopen,
            mock.patch.object(index, "prefetch_hash", return_value=sri(EXTENSION_HEX)),
        ):
            index.release_asset_hash("o", "r", "v1", "BitwigAgent.bwextension", "SHA256SUMS.txt")
        self.assertEqual(
            urlopen.call_args.args[0],
            "https://github.com/o/r/releases/download/v1/SHA256SUMS.txt",
        )

    def test_asset_is_fetched_unpacked_as_the_file_fetchurl_reads(self):
        with (
            mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(MANIFEST.encode())),
            mock.patch.object(index, "prefetch_hash", return_value=sri(EXTENSION_HEX)) as prefetch,
        ):
            index.release_asset_hash("o", "r", "v1", "BitwigAgent.bwextension")
        prefetch.assert_called_once_with(
            "https://github.com/o/r/releases/download/v1/BitwigAgent.bwextension", unpack=False
        )


class LatestTag(unittest.TestCase):
    def releases(self, body):
        return mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(body).encode()))

    def test_stable_source_uses_latest_endpoint(self):
        with self.releases({"tag_name": "v1.0.0"}) as urlopen:
            self.assertEqual(index.latest_tag("o", "r"), "v1.0.0")
        self.assertTrue(urlopen.call_args.args[0].full_url.endswith("/releases/latest"))

    def test_prerelease_source_takes_newest_non_draft_release(self):
        body = [{"tag_name": "v9.0.0", "draft": True}, {"tag_name": "v0.10.3", "draft": False}]
        with self.releases(body) as urlopen:
            self.assertEqual(index.latest_tag("o", "r", include_prereleases=True), "v0.10.3")
        self.assertIn("/releases?per_page=30", urlopen.call_args.args[0].full_url)

    def test_no_published_release_is_rejected(self):
        with self.releases([{"tag_name": "v1", "draft": True}]):
            with self.assertRaises(ValueError):
                index.latest_tag("o", "r", include_prereleases=True)


class UpdateWithExtension(unittest.TestCase):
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
                "includePrereleases": True,
            },
            "extension": {"asset": "BitwigAgent.bwextension", "hash": "sha256-old="},
        }
        (pkg / "version.json").write_text(json.dumps(self.data))
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_source_and_extension_hashes_move_with_the_version(self):
        with (
            mock.patch.object(index, "latest_tag", return_value="v1.1.0") as latest,
            mock.patch.object(index, "prefetch_hash", return_value="sha256-src=") as prefetch,
            mock.patch.object(index, "release_asset_hash", return_value="sha256-ext=") as extension,
            mock.patch.object(index, "pnpm_deps_hash") as pnpm,
        ):
            index.update("demo", check_only=False)
        latest.assert_called_once_with("o", "r", True)
        prefetch.assert_called_once_with("https://github.com/o/r/archive/refs/tags/v1.1.0.tar.gz")
        extension.assert_called_once_with("o", "r", "v1.1.0", "BitwigAgent.bwextension", "SHA256SUMS")
        pnpm.assert_not_called()
        data = index.load("demo")
        self.assertEqual(data["version"], "1.1.0")
        self.assertEqual(data["source"]["hash"], "sha256-src=")
        self.assertEqual(data["extension"], {"asset": "BitwigAgent.bwextension", "hash": "sha256-ext="})
        self.assertNotIn("pnpmDepsHash", data)


PAGE = (
    '<a href="downloads/TB_Archive_v2.9.0_linux.tar.gz">old</a>\n'
    '<a href="downloads/TB_Archive_v2.10.1_linux.tar.gz">new</a>\n'
    '<a href="downloads/TB_Archive_v2.1.8_linux.tar.gz">older</a>\n'
)
PAGE_PATTERN = r"TB_Archive_v(\d+\.\d+\.\d+)"


class PageVersion(unittest.TestCase):
    def page(self, body):
        return mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(body.encode()))

    def test_takes_the_numerically_newest_match(self):
        with self.page(PAGE):
            self.assertEqual(index.page_version("https://example.org/c", PAGE_PATTERN), "2.10.1")

    def test_sends_the_given_user_agent(self):
        with self.page(PAGE) as urlopen:
            index.page_version("https://example.org/c", PAGE_PATTERN, "Mozilla/5.0 (X11; Linux x86_64)")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("User-agent"), "Mozilla/5.0 (X11; Linux x86_64)")

    def test_page_without_match_is_rejected(self):
        with self.page("<p>no archive here</p>"):
            with self.assertRaises(ValueError):
                index.page_version("https://example.org/c", PAGE_PATTERN)

    def test_pattern_without_group_is_rejected(self):
        with self.page(PAGE):
            with self.assertRaises(IndexError):
                index.page_version("https://example.org/c", r"TB_Archive_v\d+\.\d+\.\d+")


class FileHash(unittest.TestCase):
    def test_returns_sri_of_downloaded_bytes(self):
        with mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(b"abc")):
            self.assertEqual(
                index.file_hash("https://example.org/a.tar.gz"), "sha256-ungWv48Bz+pBQUDeXa4iI7ADYaOWF3qctBD/YfIAFa0="
            )

    def test_sends_the_given_user_agent(self):
        with mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(b"abc")) as urlopen:
            index.file_hash("https://example.org/a.tar.gz", "Mozilla/5.0 (X11; Linux x86_64)")
        self.assertEqual(urlopen.call_args.args[0].get_header("User-agent"), "Mozilla/5.0 (X11; Linux x86_64)")


class UpdateFromPage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        pkg = Path(self.tmp.name) / "pkgs" / "demo"
        pkg.mkdir(parents=True)
        self.data = {
            "version": "2.1.8",
            "source": {
                "type": "page-regex",
                "url": "https://example.org/changelog.html",
                "regex": PAGE_PATTERN,
                "urlTemplate": "https://example.org/downloads/TB_Archive_v{version}_linux.tar.gz",
                "userAgent": "Mozilla/5.0 (X11; Linux x86_64)",
                "hash": "sha256-old=",
            },
        }
        (pkg / "version.json").write_text(json.dumps(self.data))
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_newer_page_version_moves_the_archive_hash(self):
        with (
            mock.patch.object(index, "page_version", return_value="2.10.1") as page,
            mock.patch.object(index, "file_hash", return_value="sha256-new=") as download,
        ):
            self.assertFalse(index.update("demo", check_only=False))
        page.assert_called_once_with(
            "https://example.org/changelog.html", PAGE_PATTERN, "Mozilla/5.0 (X11; Linux x86_64)"
        )
        download.assert_called_once_with(
            "https://example.org/downloads/TB_Archive_v2.10.1_linux.tar.gz", "Mozilla/5.0 (X11; Linux x86_64)"
        )
        data = index.load("demo")
        self.assertEqual(data["version"], "2.10.1")
        self.assertEqual(data["source"]["hash"], "sha256-new=")
        self.assertEqual(data["source"]["urlTemplate"], self.data["source"]["urlTemplate"])
        self.assertEqual(data["source"]["userAgent"], self.data["source"]["userAgent"])

    def test_current_page_version_is_not_written(self):
        with (
            mock.patch.object(index, "page_version", return_value="2.1.8"),
            mock.patch.object(index, "file_hash") as download,
        ):
            self.assertTrue(index.update("demo", check_only=False))
        download.assert_not_called()
        self.assertEqual(index.load("demo"), self.data)

    def test_check_mode_reports_newer_page_version_without_writing(self):
        with (
            mock.patch.object(index, "page_version", return_value="2.10.1"),
            mock.patch.object(index, "file_hash") as download,
        ):
            self.assertFalse(index.update("demo", check_only=True))
        download.assert_not_called()
        self.assertEqual(index.load("demo"), self.data)


class UpdateWithReleaseAsset(unittest.TestCase):
    """A source that is a release asset, not the tag archive: the archive lacks the vendored submodules."""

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
                "asset": "Demo-{version}-source.tar.gz",
                "checksums": "Demo-SHA256SUMS.txt",
            },
        }
        (pkg / "version.json").write_text(json.dumps(self.data))
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_hash_comes_from_the_verified_asset_and_the_template_is_kept(self):
        with (
            mock.patch.object(index, "latest_tag", return_value="v1.1.0"),
            mock.patch.object(index, "prefetch_hash") as prefetch,
            mock.patch.object(index, "release_asset_hash", return_value="sha256-asset=") as verified,
        ):
            index.update("demo", check_only=False)
        prefetch.assert_not_called()
        verified.assert_called_once_with("o", "r", "v1.1.0", "Demo-1.1.0-source.tar.gz", "Demo-SHA256SUMS.txt")
        data = index.load("demo")
        self.assertEqual(data["version"], "1.1.0")
        self.assertEqual(data["source"]["hash"], "sha256-asset=")
        self.assertEqual(data["source"]["asset"], "Demo-{version}-source.tar.gz")

    def test_current_version_is_not_fetched(self):
        with (
            mock.patch.object(index, "latest_tag", return_value="v1.0.0"),
            mock.patch.object(index, "release_asset_hash") as verified,
        ):
            self.assertTrue(index.update("demo", check_only=False))
        verified.assert_not_called()
        self.assertEqual(index.load("demo"), self.data)


class ManualSource(unittest.TestCase):
    """A manual source has no release to follow: the updater must not ask GitHub or write anything."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        pkg = Path(self.tmp.name) / "pkgs" / "demo"
        pkg.mkdir(parents=True)
        self.data = {
            "version": "1.0.0",
            "source": {
                "type": "manual",
                "fileName": "demo-1.0.0.tar.xz",
                "hash": "sha256-old=",
            },
        }
        (pkg / "version.json").write_text(json.dumps(self.data))
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_manual_package_is_skipped_without_network(self):
        with mock.patch.object(index, "latest_tag") as latest:
            self.assertTrue(index.update("demo", check_only=True))
            self.assertTrue(index.update("demo", check_only=False))
        latest.assert_not_called()
        self.assertEqual(index.load("demo"), self.data)

    def test_manual_package_is_still_listed_for_the_run(self):
        self.assertIn("demo", index.packages_with_versions())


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


class VersionOrder(unittest.TestCase):
    def test_numbers_compare_as_numbers(self):
        self.assertTrue(index.is_newer("2.10.1", "2.1.8"))
        self.assertFalse(index.is_newer("2.1.8", "2.10.1"))

    def test_more_numbers_are_newer_than_fewer(self):
        self.assertTrue(index.is_newer("0.10.3", "0.10"))

    def test_same_numbers_are_not_newer(self):
        self.assertFalse(index.is_newer("1.0.0", "1.0.0"))

    def test_suffixed_version_is_older_than_the_bare_one(self):
        self.assertFalse(index.is_newer("1.0.0-rc1", "1.0.0"))
        self.assertTrue(index.is_newer("1.0.0", "1.0.0-rc1"))

    def test_version_without_leading_number_is_rejected(self):
        with self.assertRaises(ValueError):
            index.version_key("release")


class Downgrade(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        pkg = Path(self.tmp.name) / "pkgs" / "demo"
        pkg.mkdir(parents=True)
        self.data = {
            "version": "1.1.0",
            "source": {
                "type": "github-release",
                "owner": "o",
                "repo": "r",
                "tagPrefix": "v",
                "hash": "sha256-old=",
            },
        }
        (pkg / "version.json").write_text(json.dumps(self.data))
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_older_release_is_kept_and_nothing_is_fetched(self):
        with (
            mock.patch.object(index, "latest_tag", return_value="v1.0.0"),
            mock.patch.object(index, "prefetch_hash") as prefetch,
        ):
            self.assertTrue(index.update("demo", check_only=False))
            self.assertTrue(index.update("demo", check_only=True))
        prefetch.assert_not_called()
        self.assertEqual(index.load("demo"), self.data)

    def test_older_release_is_not_reported_as_outdated_in_check_mode(self):
        with mock.patch.object(index, "latest_tag", return_value="v1.0.0"):
            self.assertTrue(index.update("demo", check_only=True))


class ContinuesAfterFailure(unittest.TestCase):
    def test_other_packages_are_still_updated_and_the_run_reports_the_failure(self):
        seen = []

        def fake_update(name, check_only):
            seen.append(name)
            if name == "broken":
                raise RuntimeError("no hash")
            return True

        with (
            mock.patch.object(index, "packages_with_versions", return_value=["broken", "good"]),
            mock.patch.object(index, "update", side_effect=fake_update),
            mock.patch.object(index, "append_summary") as summary,
            mock.patch("sys.stderr"),
        ):
            status = index.main([])
        self.assertEqual(seen, ["broken", "good"])
        self.assertEqual(status, 2)
        summary.assert_called_once()
        self.assertIn("`broken`", summary.call_args.args[0][1])


class Summary(unittest.TestCase):
    def test_writes_to_the_job_summary_file_when_set(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": tmp + "/s.md"}):
            index.append_summary(["### Packages", "- `a`"])
            self.assertEqual(Path(tmp, "s.md").read_text(), "### Packages\n- `a`\n")

    def test_does_nothing_outside_a_workflow(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            index.append_summary(["x"])


if __name__ == "__main__":
    unittest.main()
