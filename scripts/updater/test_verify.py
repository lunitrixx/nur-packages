"""Run with: python3 -m unittest discover -s scripts/updater -p 'test_*.py'"""

import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import verify

PROBE_RESULT = {"manual": False, "tests": ["smoke", "cli"]}


class Targets(unittest.TestCase):
    def probe(self, result):
        return mock.patch.object(verify, "nix_eval", return_value=json.dumps(result))

    def test_package_and_each_test_are_built(self):
        with self.probe(PROBE_RESULT):
            self.assertEqual(
                verify.targets("demo", "x86_64-linux"),
                [
                    ".#packages.x86_64-linux.demo",
                    ".#packages.x86_64-linux.demo.tests.smoke",
                    ".#packages.x86_64-linux.demo.tests.cli",
                ],
            )

    def test_package_without_tests_is_built_itself(self):
        with self.probe({"manual": False, "tests": []}):
            self.assertEqual(verify.targets("demo", "x86_64-linux"), [".#packages.x86_64-linux.demo"])

    def test_manual_download_is_refused_before_any_build(self):
        with self.probe({"manual": True, "tests": []}):
            with self.assertRaises(verify.BuildFailed):
                verify.targets("demo", "x86_64-linux")


class ChangedPackages(unittest.TestCase):
    def test_lists_only_changed_version_files_once_per_package(self):
        diff = "pkgs/demo/version.json\npkgs/demo/README.md\npkgs/other/version.json\n"
        with mock.patch.object(verify, "git", return_value=diff):
            self.assertEqual(verify.changed_packages(), ["demo", "other"])

    def test_nothing_changed_is_an_empty_list(self):
        with mock.patch.object(verify, "git", return_value=""):
            self.assertEqual(verify.changed_packages(), [])


class Main(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output = Path(self.tmp.name) / "output"
        self.summary = Path(self.tmp.name) / "summary"
        env = mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(self.output), "GITHUB_STEP_SUMMARY": str(self.summary)})
        env.start()
        self.addCleanup(env.stop)
        # main() reports each restored package on stderr; the tests check the outputs instead.
        quiet = mock.patch("sys.stderr", new=io.StringIO())
        quiet.start()
        self.addCleanup(quiet.stop)

    def outputs(self):
        return dict(line.split("=", 1) for line in self.output.read_text().splitlines())

    def test_good_package_is_kept_and_broken_one_is_restored_and_named(self):
        def fake_targets(name, system):
            return [f".#packages.{system}.{name}"]

        def fake_build(target):
            if "broken" in target:
                raise verify.BuildFailed("build of broken failed")

        with (
            mock.patch.object(verify, "changed_packages", return_value=["broken", "good"]),
            mock.patch.object(verify, "nix_eval", return_value="x86_64-linux"),
            mock.patch.object(verify, "targets", side_effect=fake_targets),
            mock.patch.object(verify, "build", side_effect=fake_build),
            mock.patch.object(verify, "restore") as restore,
            mock.patch.object(verify.subprocess, "run") as readme,
        ):
            self.assertEqual(verify.main(), 0)
        restore.assert_called_once_with("broken")
        readme.assert_called_once()
        self.assertIn("scripts/list/index.py", readme.call_args.args[0][1])
        self.assertEqual(self.outputs(), {"verified": "good", "failed": "broken"})
        text = self.summary.read_text()
        self.assertIn("`good`: built with its tests", text)
        self.assertIn("`broken`: kept on the old version", text)

    def test_all_good_restores_nothing_and_leaves_the_readme_alone(self):
        with (
            mock.patch.object(verify, "changed_packages", return_value=["good"]),
            mock.patch.object(verify, "nix_eval", return_value="x86_64-linux"),
            mock.patch.object(verify, "targets", return_value=[".#packages.x86_64-linux.good"]),
            mock.patch.object(verify, "build"),
            mock.patch.object(verify, "restore") as restore,
            mock.patch.object(verify.subprocess, "run") as readme,
        ):
            self.assertEqual(verify.main(), 0)
        restore.assert_not_called()
        readme.assert_not_called()
        self.assertEqual(self.outputs(), {"verified": "good", "failed": ""})

    def test_no_change_runs_no_nix_at_all(self):
        with (
            mock.patch.object(verify, "changed_packages", return_value=[]),
            mock.patch.object(verify, "nix_eval") as nix,
        ):
            self.assertEqual(verify.main(), 0)
        nix.assert_not_called()
        self.assertEqual(self.outputs(), {"verified": "", "failed": ""})


class NixEval(unittest.TestCase):
    def test_last_line_of_the_error_becomes_the_reason(self):
        failed = subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="trace\nerror: boom\n")
        with mock.patch.object(verify.subprocess, "run", return_value=failed):
            with self.assertRaises(verify.BuildFailed) as raised:
                verify.nix_eval("--json", "x")
        self.assertEqual(str(raised.exception), "evaluation failed: error: boom")


if __name__ == "__main__":
    unittest.main()
