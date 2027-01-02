"""Run with: python3 -m unittest discover -s scripts/updater -p 'test_*.py'"""

import base64
import hashlib
import io
import json
import os
import subprocess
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


def release(tag, draft=False, prerelease=False):
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease}


class ReleaseLine(unittest.TestCase):
    """A line such as 1.30 follows only the releases 1.30.x, and 1.3 never takes 1.30.x."""

    def pages(self, *bodies):
        return mock.patch.object(
            index.urllib.request,
            "urlopen",
            side_effect=[io.BytesIO(json.dumps(body).encode()) for body in bodies],
        )

    def test_takes_the_newest_release_of_the_line(self):
        with self.pages([release("v1.30.2"), release("v1.31.0"), release("v1.30.10"), release("v1.30.9")]):
            self.assertEqual(index.line_tag("o", "r", "v", "1.30"), "v1.30.10")

    def test_short_line_does_not_match_a_longer_one(self):
        body = [release("v1.30.2"), release("v1.3.9")]
        with self.pages(body):
            self.assertEqual(index.line_tag("o", "r", "v", "1.3"), "v1.3.9")
        with self.pages(body):
            self.assertEqual(index.line_tag("o", "r", "v", "1.30"), "v1.30.2")

    def test_draft_is_ignored(self):
        with self.pages([release("v1.30.9", draft=True), release("v1.30.2")]):
            self.assertEqual(index.line_tag("o", "r", "v", "1.30"), "v1.30.2")

    def test_prerelease_is_ignored_unless_included(self):
        body = [release("v1.30.9", prerelease=True), release("v1.30.2")]
        with self.pages(body):
            self.assertEqual(index.line_tag("o", "r", "v", "1.30"), "v1.30.2")
        with self.pages(body):
            self.assertEqual(index.line_tag("o", "r", "v", "1.30", include_prereleases=True), "v1.30.9")

    def test_reads_the_second_page_when_the_first_is_full(self):
        first = [release(f"v2.{n}.0") for n in range(index.RELEASES_PER_PAGE)]
        with self.pages(first, [release("v1.30.4")]) as urlopen:
            self.assertEqual(index.line_tag("o", "r", "v", "1.30"), "v1.30.4")
        self.assertIn("per_page=100&page=2", urlopen.call_args.args[0].full_url)

    def test_stops_after_the_last_page_and_names_it(self):
        full = [release(f"v2.{n}.0") for n in range(index.RELEASES_PER_PAGE)]
        with mock.patch.object(
            index.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps(full).encode())
        ) as urlopen:
            with self.assertRaises(ValueError):
                index.line_tag("o", "r", "v", "1.30")
        self.assertEqual(urlopen.call_count, index.MAX_RELEASE_PAGES)

    def test_no_release_on_the_line_is_rejected(self):
        with self.pages([release("v2.0.0"), release("v1.3.9")]):
            with self.assertRaises(ValueError):
                index.line_tag("o", "r", "v", "1.30")

    def test_other_tags_are_skipped_not_fatal(self):
        with self.pages([release("nightly"), release("v1.30.2"), release("vNext")]):
            self.assertEqual(index.line_tag("o", "r", "v", "1.30"), "v1.30.2")

    def test_line_must_be_numbers(self):
        with self.pages([release("v1.30.2")]):
            with self.assertRaises(ValueError):
                index.line_tag("o", "r", "v", "1.x")

    def test_update_moves_to_the_newest_release_of_the_line(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        pkg = Path(tmp.name) / "pkgs" / "demo"
        pkg.mkdir(parents=True)
        data = {
            "version": "1.30.2",
            "source": {
                "type": "github-release",
                "owner": "o",
                "repo": "r",
                "tagPrefix": "v",
                "line": "1.30",
                "hash": "sha256-old=",
            },
        }
        (pkg / "version.json").write_text(json.dumps(data))
        patcher = mock.patch.object(index, "PKGS", Path(tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)
        with (
            mock.patch.object(index, "line_tag", return_value="v1.30.4") as line,
            mock.patch.object(index, "latest_tag") as latest,
            mock.patch.object(index, "prefetch_hash", return_value="sha256-new="),
        ):
            index.update("demo", check_only=False)
        line.assert_called_once_with("o", "r", "v", "1.30", False)
        latest.assert_not_called()
        written = index.load("demo")
        self.assertEqual(written["version"], "1.30.4")
        self.assertEqual(written["source"]["hash"], "sha256-new=")


class DependencyHash(unittest.TestCase):
    """A hash a sub-derivation of the package reports: the build fails with the real one in its error."""

    STDERR = "error: hash mismatch\n         specified: sha256-AAAA=\n            got:    sha256-vCs+HvxbNKkNvufZDkBqKwj49AMQGi0evr75cUKpUfk=\n"

    def run_build(self, returncode, stderr=""):
        return mock.patch.object(
            index.subprocess,
            "run",
            return_value=subprocess_result(returncode, stderr),
        )

    def test_reads_the_hash_of_the_named_sub_derivation(self):
        with self.run_build(1, self.STDERR) as run:
            self.assertEqual(
                index.dependency_hash("demo", "goModules"), "sha256-vCs+HvxbNKkNvufZDkBqKwj49AMQGi0evr75cUKpUfk="
            )
        self.assertIn(
            "(builtins.getFlake (toString ./.)).packages.${builtins.currentSystem}.demo.goModules",
            run.call_args.args[0][-1],
        )

    def test_empty_path_builds_the_package_itself(self):
        with self.run_build(1, self.STDERR) as run:
            index.dependency_hash("demo", "")
        expression = run.call_args.args[0][-1]
        self.assertTrue(expression.endswith("packages.${builtins.currentSystem}.demo"))

    def test_nested_path_is_built_as_an_attribute_path(self):
        with self.run_build(1, self.STDERR) as run:
            index.dependency_hash("demo", "web.npmDeps")
        self.assertTrue(run.call_args.args[0][-1].endswith("demo.web.npmDeps"))

    def test_path_that_is_not_an_attribute_name_is_rejected_before_building(self):
        with self.run_build(1, self.STDERR) as run:
            with self.assertRaises(ValueError):
                index.dependency_hash("demo", "x}; evil")
        run.assert_not_called()

    def test_build_that_succeeds_with_the_fake_hash_is_rejected(self):
        with self.run_build(0):
            with self.assertRaises(RuntimeError):
                index.dependency_hash("demo", "goModules")

    def test_build_without_a_hash_in_its_error_is_rejected(self):
        with self.run_build(1, "error: builder failed to compile"):
            with self.assertRaises(RuntimeError):
                index.dependency_hash("demo", "goModules")

    def test_pnpm_hash_is_the_web_sub_derivation(self):
        with mock.patch.object(index, "dependency_hash", return_value="sha256-p=") as dependency:
            self.assertEqual(index.pnpm_deps_hash("demo"), "sha256-p=")
        dependency.assert_called_once_with("demo", "web")


def subprocess_result(returncode, stderr=""):
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout="", stderr=stderr)


class UpdateDependencyHashes(unittest.TestCase):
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
            "dependencyHashes": {"goModules": "sha256-oldgo=", "web.npmDeps": "sha256-oldnpm="},
        }
        self.file = pkg / "version.json"
        self.file.write_text(json.dumps(self.data, indent=2) + "\n")
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def update(self, side_effect):
        with (
            mock.patch.object(index, "latest_tag", return_value="v1.1.0"),
            mock.patch.object(index, "prefetch_hash", return_value="sha256-src="),
            mock.patch.object(index, "dependency_hash", side_effect=side_effect) as dependency,
        ):
            index.update("demo", check_only=False)
        return dependency

    def test_each_path_gets_the_real_hash_and_the_fake_one_is_written_first(self):
        seen = []

        def build(name, path):
            # The build reads version.json from disk, so the fake hash must already be there.
            seen.append((path, index.load("demo")["dependencyHashes"][path]))
            return f"sha256-new-{path}="

        dependency = self.update(build)
        self.assertEqual(
            [call.args for call in dependency.call_args_list], [("demo", "goModules"), ("demo", "web.npmDeps")]
        )
        self.assertEqual(seen, [("goModules", index.FAKE_HASH), ("web.npmDeps", index.FAKE_HASH)])
        written = index.load("demo")
        self.assertEqual(written["version"], "1.1.0")
        self.assertEqual(
            written["dependencyHashes"],
            {"goModules": "sha256-new-goModules=", "web.npmDeps": "sha256-new-web.npmDeps="},
        )

    def test_failed_read_writes_the_file_back_as_it_was(self):
        original = self.file.read_text()

        def build(name, path):
            if path == "web.npmDeps":
                raise RuntimeError("no hash in nix output")
            return "sha256-new="

        with self.assertRaises(RuntimeError):
            self.update(build)
        self.assertEqual(self.file.read_text(), original)

    def test_package_without_dependency_hashes_is_not_built(self):
        del self.data["dependencyHashes"]
        self.file.write_text(json.dumps(self.data) + "\n")
        dependency = self.update(RuntimeError("must not run"))
        dependency.assert_not_called()
        self.assertEqual(index.load("demo")["version"], "1.1.0")


class UpdatePlatforms(unittest.TestCase):
    """One release asset per Nix system: every hash is read, and all are written or none is."""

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
                "checksums": "SHA256SUMS",
                "platforms": {
                    "x86_64-linux": {"asset": "demo-{version}-linux-amd64.tar.gz", "hash": "sha256-old1="},
                    "aarch64-linux": {"asset": "demo-{version}-linux-arm64.tar.gz", "hash": "sha256-old2="},
                },
            },
        }
        self.file = pkg / "version.json"
        self.file.write_text(json.dumps(self.data, indent=2) + "\n")
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_each_platform_gets_the_hash_of_its_own_asset(self):
        with (
            mock.patch.object(index, "latest_tag", return_value="v1.1.0"),
            mock.patch.object(index, "release_asset_hash", side_effect=["sha256-amd=", "sha256-arm="]) as asset,
        ):
            self.assertFalse(index.update("demo", check_only=False))
        self.assertEqual(
            [call.args for call in asset.call_args_list],
            [
                ("o", "r", "v1.1.0", "demo-1.1.0-linux-amd64.tar.gz", "SHA256SUMS"),
                ("o", "r", "v1.1.0", "demo-1.1.0-linux-arm64.tar.gz", "SHA256SUMS"),
            ],
        )
        written = index.load("demo")
        self.assertEqual(written["version"], "1.1.0")
        self.assertEqual(
            written["source"]["platforms"],
            {
                "x86_64-linux": {"asset": "demo-{version}-linux-amd64.tar.gz", "hash": "sha256-amd="},
                "aarch64-linux": {"asset": "demo-{version}-linux-arm64.tar.gz", "hash": "sha256-arm="},
            },
        )
        self.assertNotIn("hash", written["source"])

    def test_failed_second_download_writes_nothing(self):
        original = self.file.read_text()
        with (
            mock.patch.object(index, "latest_tag", return_value="v1.1.0"),
            mock.patch.object(
                index, "release_asset_hash", side_effect=["sha256-amd=", RuntimeError("does not match SHA256SUMS")]
            ),
        ):
            with self.assertRaises(RuntimeError):
                index.update("demo", check_only=False)
        self.assertEqual(self.file.read_text(), original)

    def test_asset_and_platforms_together_are_rejected_before_any_download(self):
        self.data["source"]["asset"] = "demo-{version}.tar.gz"
        self.file.write_text(json.dumps(self.data) + "\n")
        with (
            mock.patch.object(index, "latest_tag", return_value="v1.1.0"),
            mock.patch.object(index, "release_asset_hash") as asset,
        ):
            with self.assertRaises(ValueError):
                index.update("demo", check_only=False)
        asset.assert_not_called()

    def test_check_mode_downloads_nothing(self):
        with (
            mock.patch.object(index, "latest_tag", return_value="v1.1.0"),
            mock.patch.object(index, "release_asset_hash") as asset,
        ):
            self.assertFalse(index.update("demo", check_only=True))
        asset.assert_not_called()
        self.assertEqual(index.load("demo"), self.data)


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


FIXTURES = Path(__file__).with_name("fixtures")


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def fixture_json(name: str):
    return json.loads(fixture(name))


def sri_of(algorithm: str, hex_digest: str) -> str:
    return f"{algorithm}-" + base64.b64encode(bytes.fromhex(hex_digest)).decode()


def write_package(root: str, data: dict) -> None:
    pkg = Path(root) / "pkgs" / "demo"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "version.json").write_text(json.dumps(data, indent=2) + "\n")


TRAEFIK_SOURCE_DIGEST = "9d16fbe0c59d93bb009ec42270ec87211a9ebe48e87c35fd3e3f08b0c5bb0bbd"
TRAEFIK_LINUX_AMD64_DIGEST = "363fd1d499dd6a17b9acab8650a254f9d3581f115c0d46c8f6ad21fc98743cd1"
ES_ARCHIVE = "elasticsearch-9.6.0-linux-x86_64.tar.gz"
ES_SHA512 = "7a8f2dc3e808ec3846da9cec21a5ddcba8cbac570d5180e35efe1dc990eef2399be25edebb21362524ad40b0cf8fdc7a956dffe95c99901dd15f4df1a54e255e"


class ManifestOfTraefik(unittest.TestCase):
    """traefik publishes a checksum manifest per version; it lists the binaries, not the source archive."""

    def test_manifest_lists_the_binary_archive(self):
        self.assertEqual(
            index.manifest_digest(fixture("traefik-3.8.3-checksums.txt"), "traefik_v3.8.3_linux_amd64.tar.gz"),
            TRAEFIK_LINUX_AMD64_DIGEST,
        )

    def test_manifest_does_not_list_the_source_archive(self):
        with self.assertRaises(ValueError):
            index.manifest_digest(fixture("traefik-3.8.3-checksums.txt"), "traefik-v3.8.3.src.tar.gz")


class UpdateManifestNamedByVersion(unittest.TestCase):
    """The manifest name carries the version, so it is read from the release of the new version."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        write_package(
            self.tmp.name,
            {
                "version": "3.8.2",
                "source": {
                    "type": "github-release",
                    "owner": "traefik",
                    "repo": "traefik",
                    "tagPrefix": "v",
                    "checksums": "traefik_v{version}_checksums.txt",
                    "asset": "traefik_v{version}_linux_amd64.tar.gz",
                    "hash": "sha256-old=",
                },
            },
        )
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_manifest_url_and_asset_take_the_new_version(self):
        with (
            mock.patch.object(index, "latest_tag", return_value="v3.8.3"),
            mock.patch.object(
                index.urllib.request,
                "urlopen",
                return_value=io.BytesIO(fixture("traefik-3.8.3-checksums.txt").encode()),
            ) as urlopen,
            mock.patch.object(
                index, "prefetch_hash", return_value=sri_of("sha256", TRAEFIK_LINUX_AMD64_DIGEST)
            ) as prefetch,
        ):
            self.assertFalse(index.update("demo", check_only=False))
        self.assertEqual(
            urlopen.call_args.args[0],
            "https://github.com/traefik/traefik/releases/download/v3.8.3/traefik_v3.8.3_checksums.txt",
        )
        prefetch.assert_called_once_with(
            "https://github.com/traefik/traefik/releases/download/v3.8.3/traefik_v3.8.3_linux_amd64.tar.gz",
            unpack=False,
        )
        self.assertEqual(index.load("demo")["source"]["hash"], sri_of("sha256", TRAEFIK_LINUX_AMD64_DIGEST))


class ApiDigest(unittest.TestCase):
    """GitHub records a sha256 digest for every asset; the updater checks the download against it."""

    def api(self, body):
        return mock.patch.object(index, "github_json", return_value=body)

    def test_release_digests_map_each_asset_to_its_sha256(self):
        with self.api(fixture_json("traefik-release.json")) as api:
            digests = index.release_digests("traefik", "traefik", "v3.8.3")
        self.assertEqual(digests["traefik-v3.8.3.src.tar.gz"], TRAEFIK_SOURCE_DIGEST)
        self.assertEqual(digests["traefik_v3.8.3_linux_amd64.tar.gz"], TRAEFIK_LINUX_AMD64_DIGEST)
        self.assertIn("/releases/tags/v3.8.3", api.call_args.args[0])

    def test_velociraptor_asset_digest_is_read_from_its_release(self):
        with self.api(fixture_json("velociraptor-release.json")):
            digests = index.release_digests("Velocidex", "velociraptor", "v0.77.6")
        self.assertEqual(
            digests["velociraptor-v0.77.6-linux-amd64.gz"],
            "6ee4889530aa4fff2d333e6908d0fa67b72c40f6a95782d4d7721dd25c3fea49",
        )

    def test_digest_of_another_algorithm_is_rejected(self):
        body = fixture_json("traefik-release.json")
        body["assets"][0]["digest"] = "sha512:" + "0" * 128
        with self.api(body):
            with self.assertRaises(ValueError):
                index.release_digests("traefik", "traefik", "v3.8.3")

    def test_download_that_matches_its_digest_gives_the_sri(self):
        with (
            self.api(fixture_json("traefik-release.json")),
            mock.patch.object(index, "prefetch_hash", return_value=sri_of("sha256", TRAEFIK_SOURCE_DIGEST)) as prefetch,
        ):
            sri = index.release_digest_hash("traefik", "traefik", "v3.8.3", "traefik-v3.8.3.src.tar.gz")
        self.assertEqual(sri, sri_of("sha256", TRAEFIK_SOURCE_DIGEST))
        prefetch.assert_called_once_with(
            "https://github.com/traefik/traefik/releases/download/v3.8.3/traefik-v3.8.3.src.tar.gz", unpack=False
        )

    def test_download_that_differs_from_its_digest_is_rejected(self):
        with (
            self.api(fixture_json("traefik-release.json")),
            mock.patch.object(index, "prefetch_hash", return_value=sri_of("sha256", "0" * 64)),
        ):
            with self.assertRaises(RuntimeError):
                index.release_digest_hash("traefik", "traefik", "v3.8.3", "traefik-v3.8.3.src.tar.gz")

    def test_asset_without_a_digest_is_rejected_before_download(self):
        with self.api(fixture_json("traefik-release.json")), mock.patch.object(index, "prefetch_hash") as prefetch:
            with self.assertRaises(ValueError):
                index.release_digest_hash("traefik", "traefik", "v3.8.3", "not-published.tar.gz")
        prefetch.assert_not_called()


class UpdateApiDigest(unittest.TestCase):
    """A source that takes its asset's hash from the API digest names that in hashFrom; no manifest is read."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.source = {
            "type": "github-release",
            "owner": "traefik",
            "repo": "traefik",
            "tagPrefix": "v",
            "asset": "traefik-v{version}.src.tar.gz",
            "hashFrom": "api-digest",
            "hash": "sha256-old=",
        }
        write_package(self.tmp.name, {"version": "3.8.2", "source": self.source})
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_source_archive_takes_its_api_digest_and_no_manifest_is_fetched(self):
        with (
            mock.patch.object(index, "latest_tag", return_value="v3.8.3"),
            mock.patch.object(index, "github_json", return_value=fixture_json("traefik-release.json")),
            mock.patch.object(index, "prefetch_hash", return_value=sri_of("sha256", TRAEFIK_SOURCE_DIGEST)),
            mock.patch.object(index.urllib.request, "urlopen", side_effect=AssertionError("no manifest")),
        ):
            self.assertFalse(index.update("demo", check_only=False))
        data = index.load("demo")
        self.assertEqual(data["version"], "3.8.3")
        self.assertEqual(data["source"]["hash"], sri_of("sha256", TRAEFIK_SOURCE_DIGEST))

    def test_manifest_and_api_digest_together_are_rejected_before_any_download(self):
        self.source["checksums"] = "traefik_v{version}_checksums.txt"
        write_package(self.tmp.name, {"version": "3.8.2", "source": self.source})
        with (
            mock.patch.object(index, "latest_tag", return_value="v3.8.3"),
            mock.patch.object(index, "github_json") as api,
            mock.patch.object(index, "prefetch_hash") as prefetch,
        ):
            with self.assertRaises(ValueError):
                index.update("demo", check_only=False)
        api.assert_not_called()
        prefetch.assert_not_called()

    def test_unknown_hash_from_is_rejected(self):
        self.source["hashFrom"] = "trust-me"
        write_package(self.tmp.name, {"version": "3.8.2", "source": self.source})
        with mock.patch.object(index, "latest_tag", return_value="v3.8.3"):
            with self.assertRaises(ValueError):
                index.update("demo", check_only=False)


class ChecksumSuffix(unittest.TestCase):
    """A vendor publishes <archive>.sha512 next to each archive; the download is compared with it."""

    def test_file_hash_takes_the_named_algorithm(self):
        with mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(b"abc")):
            self.assertEqual(
                index.file_hash("https://example.org/a.tar.gz", None, "sha512"),
                "sha512-" + base64.b64encode(hashlib.sha512(b"abc").digest()).decode(),
            )

    def test_file_hash_rejects_an_unknown_algorithm(self):
        with self.assertRaises(ValueError):
            index.file_hash("https://example.org/a.tar.gz", None, "md5")

    def test_unknown_suffix_is_rejected_before_download(self):
        with mock.patch.object(index.urllib.request, "urlopen") as urlopen:
            with self.assertRaises(ValueError):
                index.checksum_file_hash("https://example.org/a.tar.gz", ".md5")
        urlopen.assert_not_called()

    def test_download_matching_the_vendor_sha512_gives_the_sri(self):
        url = f"https://artifacts.elastic.co/downloads/elasticsearch/{ES_ARCHIVE}"
        with (
            mock.patch.object(
                index.urllib.request, "urlopen", return_value=io.BytesIO(fixture(f"{ES_ARCHIVE}.sha512").encode())
            ) as urlopen,
            mock.patch.object(index, "file_hash", return_value=sri_of("sha512", ES_SHA512)) as download,
        ):
            self.assertEqual(index.checksum_file_hash(url, ".sha512"), sri_of("sha512", ES_SHA512))
        self.assertEqual(urlopen.call_args.args[0].full_url, url + ".sha512")
        download.assert_called_once_with(url, None, "sha512")

    def test_download_that_differs_from_the_vendor_sha512_is_rejected(self):
        url = f"https://artifacts.elastic.co/downloads/elasticsearch/{ES_ARCHIVE}"
        with (
            mock.patch.object(
                index.urllib.request, "urlopen", return_value=io.BytesIO(fixture(f"{ES_ARCHIVE}.sha512").encode())
            ),
            mock.patch.object(index, "file_hash", return_value=sri_of("sha512", "0" * 128)),
        ):
            with self.assertRaises(RuntimeError):
                index.checksum_file_hash(url, ".sha512")

    def test_checksum_file_that_does_not_name_the_archive_is_rejected(self):
        with (
            mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(b"abc  other.tar.gz\n")),
            mock.patch.object(index, "file_hash") as download,
        ):
            with self.assertRaises(ValueError):
                index.checksum_file_hash(
                    f"https://artifacts.elastic.co/downloads/elasticsearch/{ES_ARCHIVE}", ".sha512"
                )
        download.assert_not_called()


class ElasticPage(unittest.TestCase):
    """The download page names each archive in its JSON; the pattern takes the newest version it names."""

    def test_page_names_the_newest_linux_archive(self):
        with mock.patch.object(
            index.urllib.request,
            "urlopen",
            return_value=io.BytesIO(fixture("elasticsearch-download-page.txt").encode()),
        ):
            self.assertEqual(
                index.page_version(
                    "https://www.elastic.co/downloads/elasticsearch",
                    r"elasticsearch-(\d+\.\d+\.\d+)-linux-x86_64\.tar\.gz",
                ),
                "9.6.0",
            )


class UpdateFromPageWithChecksum(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = {
            "version": "9.5.0",
            "source": {
                "type": "page-regex",
                "url": "https://www.elastic.co/downloads/elasticsearch",
                "regex": r"elasticsearch-(\d+\.\d+\.\d+)-linux-x86_64\.tar\.gz",
                "urlTemplate": "https://artifacts.elastic.co/downloads/elasticsearch/elasticsearch-{version}-linux-x86_64.tar.gz",
                "checksumSuffix": ".sha512",
                "hash": "sha512-old=",
            },
        }
        write_package(self.tmp.name, self.data)
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_newer_version_takes_the_vendor_sha512(self):
        with (
            mock.patch.object(index, "page_version", return_value="9.6.0"),
            mock.patch.object(
                index.urllib.request, "urlopen", return_value=io.BytesIO(fixture(f"{ES_ARCHIVE}.sha512").encode())
            ),
            mock.patch.object(index, "file_hash", return_value=sri_of("sha512", ES_SHA512)),
        ):
            self.assertFalse(index.update("demo", check_only=False))
        data = index.load("demo")
        self.assertEqual(data["version"], "9.6.0")
        self.assertEqual(data["source"]["hash"], sri_of("sha512", ES_SHA512))
        self.assertEqual(data["source"]["urlTemplate"], self.data["source"]["urlTemplate"])


class ReleaseTagsOfTheNewSources(unittest.TestCase):
    """Release lists as the vendors publish them: CIPP tags carry a v, timescaledb-toolkit tags carry no prefix."""

    def releases(self, name):
        return mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(fixture(name).encode()))

    def test_cipp_line_takes_the_newest_tag_of_the_line(self):
        with self.releases("cipp-releases.json"):
            self.assertEqual(index.line_tag("KelvinTegelaar", "CIPP", "v", "10.6"), "v10.6.0")

    def test_toolkit_tag_without_prefix_is_a_version(self):
        with self.releases("timescaledb-toolkit-releases.json"):
            self.assertEqual(index.line_tag("timescale", "timescaledb-toolkit", "", "1.29"), "1.29.0")
        self.assertEqual(index.tag_to_version("1.30.0", ""), "1.30.0")


class NpmPicking(unittest.TestCase):
    """The npm source follows a dist-tag, or a line of versions; an unpublished name has neither."""

    def document(self):
        return fixture_json("meshcentral-packument.json")

    def test_latest_dist_tag_is_the_version(self):
        self.assertEqual(index.pick_npm_version(self.document(), {"package": "meshcentral"}), "1.3.3")

    def test_named_dist_tag_is_the_version(self):
        self.assertEqual(
            index.pick_npm_version(self.document(), {"package": "meshcentral", "distTag": "stable"}), "1.3.1"
        )

    def test_unknown_dist_tag_is_rejected(self):
        with self.assertRaises(ValueError):
            index.pick_npm_version(self.document(), {"package": "meshcentral", "distTag": "next"})

    def test_line_takes_the_newest_bare_version_of_the_line(self):
        document = {
            "dist-tags": {"latest": "1.3.3"},
            "versions": {v: {} for v in ["1.3.1", "1.3.3", "1.3.4-beta.1", "1.30.0", "1.4.0"]},
        }
        self.assertEqual(index.pick_npm_version(document, {"package": "demo", "line": "1.3"}), "1.3.3")
        self.assertEqual(
            index.pick_npm_version(document, {"package": "demo", "line": "1.3", "includePrereleases": True}),
            "1.3.4-beta.1",
        )

    def test_line_without_a_version_is_rejected(self):
        with self.assertRaises(ValueError):
            index.pick_npm_version(self.document(), {"package": "meshcentral", "line": "2"})

    def test_unpublished_name_is_rejected_with_its_reason(self):
        with self.assertRaisesRegex(ValueError, "publishes no version"):
            index.pick_npm_version(fixture_json("forgejo-mcp-unpublished.json"), {"package": "forgejo-mcp"})

    def test_line_and_dist_tag_together_are_rejected(self):
        with self.assertRaises(ValueError):
            index.pick_npm_version(self.document(), {"package": "meshcentral", "line": "1.3", "distTag": "stable"})


class NpmRegistry(unittest.TestCase):
    def registry(self, body):
        return mock.patch.object(index.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(body).encode()))

    def test_integrity_of_a_version_is_its_sri_sha512(self):
        with self.registry(fixture_json("meshcentral-packument.json")):
            self.assertEqual(
                index.npm_integrity("meshcentral", "1.3.3"),
                fixture_json("meshcentral-packument.json")["versions"]["1.3.3"]["dist"]["integrity"],
            )

    def test_version_without_sha512_integrity_is_rejected(self):
        body = {"versions": {"1.0.0": {"dist": {"shasum": "815d3aecb0aa02ffd0a84e9c0a21b1665be15c85"}}}}
        with self.registry(body):
            with self.assertRaises(ValueError):
                index.npm_integrity("demo", "1.0.0")

    def test_scoped_name_is_escaped_in_the_registry_url(self):
        with self.registry({"dist-tags": {"latest": "1.0.0"}, "versions": {}}) as urlopen:
            index.npm_document("@scope/pkg")
        self.assertEqual(urlopen.call_args.args[0], "https://registry.npmjs.org/@scope%2Fpkg")


class UpdateNpm(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        write_package(
            self.tmp.name,
            {"version": "1.3.1", "source": {"type": "npm", "package": "meshcentral", "hash": "sha512-old=="}},
        )
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_newer_dist_tag_moves_version_and_integrity(self):
        body = fixture_json("meshcentral-packument.json")
        with mock.patch.object(
            index.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps(body).encode())
        ):
            self.assertFalse(index.update("demo", check_only=False))
        data = index.load("demo")
        self.assertEqual(data["version"], "1.3.3")
        self.assertEqual(data["source"]["hash"], body["versions"]["1.3.3"]["dist"]["integrity"])

    def test_unpublished_package_keeps_its_version(self):
        body = fixture_json("forgejo-mcp-unpublished.json")
        original = (Path(self.tmp.name) / "pkgs" / "demo" / "version.json").read_text()
        with mock.patch.object(
            index.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps(body).encode())
        ):
            with self.assertRaises(ValueError):
                index.update("demo", check_only=False)
        self.assertEqual((Path(self.tmp.name) / "pkgs" / "demo" / "version.json").read_text(), original)


class Components(unittest.TestCase):
    """A component has its own version and source, and moves without the main version."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = {
            "version": "1.0.0",
            "source": {"type": "github-release", "owner": "o", "repo": "main", "tagPrefix": "v", "hash": "sha256-old="},
            "components": {
                "web": {
                    "version": "10.6.0",
                    "source": {
                        "type": "github-release",
                        "owner": "o",
                        "repo": "web",
                        "tagPrefix": "v",
                        "hash": "sha256-oldweb=",
                    },
                }
            },
        }
        write_package(self.tmp.name, self.data)
        patcher = mock.patch.object(index, "PKGS", Path(self.tmp.name) / "pkgs")
        patcher.start()
        self.addCleanup(patcher.stop)

    def latest(self, owner, repo, include_prereleases=False):
        return "v1.0.0" if repo == "main" else "v10.7.0"

    def test_newer_component_moves_alone(self):
        with (
            mock.patch.object(index, "latest_tag", side_effect=self.latest),
            mock.patch.object(index, "prefetch_hash", return_value="sha256-newweb="),
        ):
            self.assertFalse(index.update("demo", check_only=False))
        data = index.load("demo")
        self.assertEqual(data["version"], "1.0.0")
        self.assertEqual(data["source"]["hash"], "sha256-old=")
        self.assertEqual(data["components"]["web"]["version"], "10.7.0")
        self.assertEqual(data["components"]["web"]["source"]["hash"], "sha256-newweb=")

    def test_check_mode_reports_the_component_and_writes_nothing(self):
        with (
            mock.patch.object(index, "latest_tag", side_effect=self.latest),
            mock.patch.object(index, "prefetch_hash") as prefetch,
        ):
            self.assertFalse(index.update("demo", check_only=True))
        prefetch.assert_not_called()
        self.assertEqual(index.load("demo"), self.data)

    def test_failing_component_restores_the_whole_file(self):
        original = (Path(self.tmp.name) / "pkgs" / "demo" / "version.json").read_text()
        with (
            mock.patch.object(index, "latest_tag", side_effect=self.latest),
            mock.patch.object(index, "prefetch_hash", side_effect=RuntimeError("download failed")),
        ):
            with self.assertRaises(RuntimeError):
                index.update("demo", check_only=False)
        self.assertEqual((Path(self.tmp.name) / "pkgs" / "demo" / "version.json").read_text(), original)

    def test_current_package_and_components_are_reported_current(self):
        self.data["components"]["web"]["version"] = "10.7.0"
        write_package(self.tmp.name, self.data)
        with (
            mock.patch.object(index, "latest_tag", side_effect=self.latest),
            mock.patch.object(index, "prefetch_hash") as prefetch,
        ):
            self.assertTrue(index.update("demo", check_only=False))
        prefetch.assert_not_called()


class ReleaseHashModes(unittest.TestCase):
    """The three ways a release asset's hash is checked, and which of them a source may combine."""

    URL = "https://github.com/o/r/releases/download/v1.0.0/demo-1.0.0.tar.gz"

    def test_checksum_suffix_on_a_release_asset_reads_the_asset_next_to_it(self):
        source = {"type": "github-release", "checksumSuffix": ".sha512"}
        with mock.patch.object(index, "checksum_file_hash", return_value="sha512-ok=") as check:
            self.assertEqual(index.release_hash(source, "o", "r", "v1.0.0", "demo-1.0.0.tar.gz", "1.0.0"), "sha512-ok=")
        check.assert_called_once_with(self.URL, ".sha512")

    def test_checksum_manifest_takes_the_version_in_its_name(self):
        source = {"type": "github-release", "checksums": "demo_{version}_SHA256.txt"}
        with mock.patch.object(index, "release_asset_hash", return_value="sha256-ok=") as manifest:
            index.release_hash(source, "o", "r", "v1.0.0", "demo.tar.gz", "1.0.0")
        manifest.assert_called_once_with("o", "r", "v1.0.0", "demo.tar.gz", "demo_1.0.0_SHA256.txt")

    def test_checksum_suffix_and_checksums_together_are_rejected(self):
        source = {"type": "github-release", "checksums": "SHA256SUMS", "checksumSuffix": ".sha256"}
        with (
            mock.patch.object(index, "checksum_file_hash") as check,
            mock.patch.object(index, "release_asset_hash") as manifest,
        ):
            with self.assertRaises(ValueError):
                index.release_hash(source, "o", "r", "v1.0.0", "demo.tar.gz", "1.0.0")
        check.assert_not_called()
        manifest.assert_not_called()

    def test_api_digest_and_checksum_suffix_together_are_rejected(self):
        source = {"type": "github-release", "hashFrom": "api-digest", "checksumSuffix": ".sha256"}
        with mock.patch.object(index, "release_digest_hash") as digest:
            with self.assertRaises(ValueError):
                index.release_hash(source, "o", "r", "v1.0.0", "demo.tar.gz", "1.0.0")
        digest.assert_not_called()


if __name__ == "__main__":
    unittest.main()
