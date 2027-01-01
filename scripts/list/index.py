#!/usr/bin/env python3
"""Write the package table between the markers in README.md.

The table is generated from the flake's `packages` output, so the README cannot
drift from what the flake exposes.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
EXTRACT = ROOT / "scripts" / "list" / "extract.nix"
START = "<!-- packages:start -->"
END = "<!-- packages:end -->"


def evaluate_packages() -> dict:
    extract = "(" + EXTRACT.read_text() + ")"
    system = subprocess.run(
        ["nix", "eval", "--raw", "--impure", "--expr", "builtins.currentSystem"],
        check=True,
        capture_output=True,
        text=True,
        cwd=ROOT,
    ).stdout
    result = subprocess.run(
        [
            "nix",
            "eval",
            "--json",
            f".#packages.{system}",
            "--apply",
            extract,
        ],
        check=True,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    return json.loads(result.stdout)


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render(packages: dict) -> str:
    lines = [
        "| Name | Type | Version | Description | Licence |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name in sorted(packages):
        info = packages[name]
        lines.append(
            "| "
            + " | ".join(
                cell(value)
                for value in (
                    f"`{name}`",
                    info["type"],
                    info["version"] + (" (manual)" if info.get("manual") else ""),
                    info["description"],
                    info["license"],
                )
            )
            + " |"
        )
    return "\n".join(lines)


def replace_block(text: str, body: str) -> str:
    start = text.index(START) + len(START)
    end = text.index(END)
    if end < start:
        raise ValueError("packages:end precedes packages:start in README.md")
    return text[:start] + "\n" + body + "\n" + text[end:]


def is_current(text: str, table: str) -> bool:
    return replace_block(text, table) == text


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="report a stale table with exit 1, write nothing")
    parser.add_argument(
        "--packages-json",
        type=Path,
        help="read the package metadata from this JSON file instead of nix eval",
    )
    args = parser.parse_args(argv)

    if args.packages_json is not None:
        packages = json.loads(args.packages_json.read_text())
    else:
        packages = evaluate_packages()
    table = render(packages)
    text = README.read_text()

    if args.check:
        if is_current(text, table):
            print("README.md package table is current")
            return 0
        print(
            "README.md package table is stale: run python3 scripts/list/index.py and commit the result",
            file=sys.stderr,
        )
        return 1

    README.write_text(replace_block(text, table))
    print(f"wrote {len(table.splitlines()) - 2} packages to README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
