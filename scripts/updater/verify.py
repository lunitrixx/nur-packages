#!/usr/bin/env python3
"""Build every package the updater changed and keep only the ones that build.

A changed package whose build or one of its tests fails goes back to the version.json
in HEAD, so it stays on its old version. The packages that were kept and the ones that
were restored go to GITHUB_OUTPUT and to the job summary. The caller decides from the
"failed" output whether the run is red.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

from index import ROOT, append_summary

# One nix eval tells what the build needs: whether CI can build the package at all, and
# which passthru.tests it has. Packages without tests are built as they are.
PROBE = "p: { manual = p.passthru.requiresManualDownload or false; tests = builtins.attrNames (p.tests or { }); }"


class BuildFailed(Exception):
    pass


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def nix_eval(*args: str) -> str:
    result = subprocess.run(["nix", "eval", *args], cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        last = (result.stderr.strip().splitlines() or ["no message"])[-1]
        raise BuildFailed(f"evaluation failed: {last}")
    return result.stdout


def changed_packages() -> list[str]:
    paths = git("diff", "--name-only", "HEAD", "--", "pkgs").split()
    return sorted(Path(path).parent.name for path in paths if path.endswith("/version.json"))


def targets(name: str, system: str) -> list[str]:
    """The package and each of its tests, as flake attribute paths."""
    attribute = f".#packages.{system}.{name}"
    probe = json.loads(nix_eval("--json", attribute, "--apply", PROBE))
    if probe["manual"]:
        raise BuildFailed("needs a manual download, which the job cannot build")
    return [attribute, *(f"{attribute}.tests.{test}" for test in probe["tests"])]


def build(target: str) -> None:
    result = subprocess.run(["nix", "build", "--no-link", "--print-build-logs", target], check=False, cwd=ROOT)
    if result.returncode:
        raise BuildFailed(f"build of {target} failed")


def restore(name: str) -> None:
    git("checkout", "HEAD", "--", f"pkgs/{name}/version.json")


def write_output(key: str, value: str) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as output:
            output.write(f"{key}={value}\n")


def main() -> int:
    names = changed_packages()
    kept: list[str] = []
    restored: dict[str, str] = {}
    if names:
        system = nix_eval("--raw", "--impure", "--expr", "builtins.currentSystem").strip()
        for name in names:
            try:
                for target in targets(name, system):
                    build(target)
            except BuildFailed as error:
                restore(name)
                restored[name] = str(error)
            else:
                kept.append(name)
        if restored:
            # The README row shows the version on disk, which is the restored one now.
            subprocess.run([sys.executable, str(ROOT / "scripts" / "list" / "index.py")], cwd=ROOT, check=True)
        append_summary(
            [
                "### Packages",
                *(f"- `{name}`: built with its tests" for name in kept),
                *(f"- `{name}`: kept on the old version, {reason}" for name, reason in restored.items()),
            ]
        )
    write_output("verified", " ".join(kept))
    write_output("failed", " ".join(restored))
    for name, reason in restored.items():
        print(f"{name}: restored to HEAD: {reason}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
