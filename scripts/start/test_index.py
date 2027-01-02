"""Run with: python3 -m unittest discover -s scripts/start -p 'test_*.py'"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import index


class ParseArgs(unittest.TestCase):
    def assertRejected(self, argv):
        # argparse reports a refused combination on stderr before it exits; the test only checks the exit.
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            index.parse_args(argv)

    def test_packages_in_the_order_given(self):
        args = index.parse_args(["php85", "redis"])
        self.assertEqual(args.packages, ["php85", "redis"])
        self.assertFalse(args.all)
        self.assertFalse(args.list)
        self.assertFalse(args.rebuild)

    def test_all_list_and_rebuild_are_flags(self):
        args = index.parse_args(["--all", "--rebuild"])
        self.assertTrue(args.all)
        self.assertTrue(args.rebuild)
        self.assertTrue(index.parse_args(["--list"]).list)

    def test_nothing_to_do_is_an_error(self):
        self.assertRejected([])

    def test_all_with_a_name_is_an_error(self):
        self.assertRejected(["--all", "redis"])

    def test_list_with_a_name_is_an_error(self):
        self.assertRejected(["--list", "redis"])


class Plan(unittest.TestCase):
    TABLE = {"alpha": True, "beta": False, "gamma": True}

    def test_all_runs_every_package_with_a_start_test_in_name_order(self):
        self.assertEqual(index.plan_names(index.parse_args(["--all"]), self.TABLE), ["alpha", "gamma"])

    def test_named_packages_keep_their_order(self):
        names = index.plan_names(index.parse_args(["gamma", "alpha"]), self.TABLE)
        self.assertEqual(names, ["gamma", "alpha"])

    def test_unknown_and_untested_names_are_reported_as_such(self):
        names = index.plan_names(index.parse_args(["beta", "delta"]), self.TABLE)
        self.assertEqual(names, ["beta", "delta"])
        self.assertEqual(index.missing_status("beta", self.TABLE), "no start test")
        self.assertEqual(index.missing_status("delta", self.TABLE), "unknown package")


class BuildCommand(unittest.TestCase):
    def test_builds_without_link(self):
        command = index.build_command(".#packages.x86_64-linux.redis.startTest", rebuild=False)
        self.assertEqual(command, ["nix", "build", "--no-link", ".#packages.x86_64-linux.redis.startTest"])

    def test_rebuild_repeats_the_test(self):
        command = index.build_command(".#packages.x86_64-linux.redis.startTest", rebuild=True)
        self.assertIn("--rebuild", command)
        self.assertEqual(command[-1], ".#packages.x86_64-linux.redis.startTest")


class LogTail(unittest.TestCase):
    def test_keeps_the_last_lines_only(self):
        text = "\n".join(f"line {number}" for number in range(100)) + "\n"
        self.assertEqual(index.tail(text, 3), ["line 97", "line 98", "line 99"])

    def test_short_text_is_returned_whole(self):
        self.assertEqual(index.tail("one\ntwo\n", 40), ["one", "two"])


class Format(unittest.TestCase):
    def test_ok_line_has_the_time(self):
        line = index.format_outcome(index.Outcome("redis", "ok", 28.4))
        self.assertEqual(line, "redis: ok (28 s)")

    def test_failed_line_is_followed_by_the_log_lines(self):
        outcome = index.Outcome("redis", "failed", 12.0, ["first", "last"])
        self.assertEqual(index.format_outcome(outcome).splitlines(), ["redis: failed (12 s)", "    first", "    last"])

    def test_untested_line_has_no_time(self):
        self.assertEqual(index.format_outcome(index.Outcome("beta", "no start test")), "beta: no start test")


class Exit(unittest.TestCase):
    def test_zero_only_when_every_outcome_is_ok(self):
        ok = index.Outcome("alpha", "ok", 1.0)
        self.assertEqual(index.exit_status([ok]), 0)
        self.assertEqual(index.exit_status([ok, index.Outcome("beta", "failed", 1.0)]), 1)
        self.assertEqual(index.exit_status([ok, index.Outcome("beta", "no start test")]), 1)
        self.assertEqual(index.exit_status([ok, index.Outcome("delta", "unknown package")]), 1)


class Lock(unittest.TestCase):
    def test_creates_the_lock_file_in_the_given_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with index.exclusive(Path(directory)):
                self.assertTrue((Path(directory) / index.LOCK_NAME).exists())


class ListOutput(unittest.TestCase):
    def test_every_package_with_its_state(self):
        lines = index.render_list({"beta": False, "alpha": True}).splitlines()
        self.assertEqual(lines, ["alpha: start test", "beta: no start test"])


if __name__ == "__main__":
    unittest.main()
