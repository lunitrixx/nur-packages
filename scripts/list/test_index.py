"""Run with: python3 -m unittest discover -s scripts/list -p 'test_*.py'"""

import unittest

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


class ReplaceBlock(unittest.TestCase):
    def test_replaces_only_between_markers(self):
        text = f"before\n{index.START}\nold\n{index.END}\nafter\n"
        result = index.replace_block(text, "new")
        self.assertEqual(result, f"before\n{index.START}\nnew\n{index.END}\nafter\n")


if __name__ == "__main__":
    unittest.main()
