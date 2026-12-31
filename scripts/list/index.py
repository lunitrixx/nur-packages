#!/usr/bin/env python3
"""Write the package table between the markers in README.md.

The table is generated from the flake's `packages` output, so the README cannot
drift from what the flake exposes.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKGS = ROOT / "pkgs"
README = ROOT / "README.md"
START = "<!-- packages:start -->"
END = "<!-- packages:end -->"

# Evaluated per package; no package is built. meta.license is one licence or a
# list of them: a list is shown with " AND ", because every listed licence applies.
EXTRACT = """
pkgs: builtins.mapAttrs (name: pkg: {
  type = pkg.passthru.packageType or "";
  version = pkg.version or "";
  description = pkg.meta.description or "";
  license =
    let
      licenses = pkg.meta.license or [ ];
      list = if builtins.isList licenses then licenses else [ licenses ];
    in
    builtins.concatStringsSep " AND " (map (l: l.spdxId or l.shortName or "") list);
}) pkgs
"""


def evaluate_packages() -> dict:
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
            EXTRACT,
        ],
        check=True,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    return json.loads(result.stdout)


def is_manual(name: str) -> bool:
    """A package whose version.json has a manual source is updated by hand."""
    path = PKGS / name / "version.json"
    if not path.exists():
        return False
    return json.loads(path.read_text())["source"]["type"] == "manual"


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


def main() -> int:
    packages = evaluate_packages()
    for name, info in packages.items():
        info["manual"] = is_manual(name)
    table = render(packages)
    README.write_text(replace_block(README.read_text(), table))
    print(f"wrote {len(table.splitlines()) - 2} packages to README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
