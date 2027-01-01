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


class ReplaceBlock(unittest.TestCase):
    def test_replaces_only_between_markers(self):
        text = f"before\n{index.START}\nold\n{index.END}\nafter\n"
        result = index.replace_block(text, "new")
        self.assertEqual(result, f"before\n{index.START}\nnew\n{index.END}\nafter\n")


class Check(unittest.TestCase):
    PACKAGES = {"demo": {"type": "custom", "version": "1.0", "description": "d", "license": "MIT"}}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.packages_json = Path(self.tmp.name) / "packages.json"
        self.packages_json.write_text(json.dumps(self.PACKAGES))
        self.table = index.render(self.PACKAGES)

    def run_check(self, readme_text):
        readme = Path(self.tmp.name) / "README.md"
        readme.write_text(readme_text)
        with mock.patch.object(index, "README", readme):
            return index.main(["--check", "--packages-json", str(self.packages_json)])

    def test_current_table_passes(self):
        text = f"before\n{index.START}\n{self.table}\n{index.END}\nafter\n"
        self.assertEqual(self.run_check(text), 0)

    def test_stale_table_fails_and_writes_nothing(self):
        stale = f"before\n{index.START}\nold\n{index.END}\nafter\n"
        self.assertEqual(self.run_check(stale), 1)
        self.assertEqual(index.is_current(stale, self.table), False)


if __name__ == "__main__":
    unittest.main()
