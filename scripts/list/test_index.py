"""Run with: python3 -m unittest discover -s scripts/list -p 'test_*.py'"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import index


class Render(unittest.TestCase):
    def test_table_row_per_package_sorted_by_name(self):
        packages = {
            "zeta": {"type": "custom", "version": "1.0", "description": "last", "license": "MIT"},
            "alpha": {"type": "modified", "version": "2.0", "description": "a | b", "license": "GPL-3.0-only"},
        }
        lines = index.render(packages).splitlines()
        self.assertEqual(lines[2], "| `alpha` | modified | 2.0 | a \\| b | GPL-3.0-only |")
        self.assertEqual(lines[3], "| `zeta` | custom | 1.0 | last | MIT |")


class ManualMarker(unittest.TestCase):
    def test_manual_package_shows_its_update_kind_after_the_version(self):
        packages = {
            "demo": {"type": "custom", "version": "1.0", "description": "d", "license": "MIT", "manual": True},
        }
        self.assertEqual(index.render(packages).splitlines()[2], "| `demo` | custom | 1.0 (manual) | d | MIT |")

    def test_is_manual_reads_the_source_type_of_version_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkgs = Path(tmp) / "pkgs"
            for name, source_type in (("manual-pkg", "manual"), ("auto-pkg", "github-release")):
                (pkgs / name).mkdir(parents=True)
                (pkgs / name / "version.json").write_text(json.dumps({"version": "1", "source": {"type": source_type}}))
            with mock.patch.object(index, "PKGS", pkgs):
                self.assertTrue(index.is_manual("manual-pkg"))
                self.assertFalse(index.is_manual("auto-pkg"))

    def test_package_without_version_json_is_not_manual(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(index, "PKGS", Path(tmp)):
                self.assertFalse(index.is_manual("no-such-pkg"))


class ReplaceBlock(unittest.TestCase):
    def test_replaces_only_between_markers(self):
        text = f"before\n{index.START}\nold\n{index.END}\nafter\n"
        result = index.replace_block(text, "new")
        self.assertEqual(result, f"before\n{index.START}\nnew\n{index.END}\nafter\n")


if __name__ == "__main__":
    unittest.main()
