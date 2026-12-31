#!/usr/bin/env python3
"""Keep pkgs/<name>/version.json on the newest GitHub release of its source.

Without arguments every pkgs/*/version.json is updated. With --check nothing is
written; the exit status is 1 when a newer release exists, 0 when all are current.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKGS = ROOT / "pkgs"
# Replaces a hash that is not known yet. Nix reports the real one in the error.
FAKE_HASH = "sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
GOT_HASH = re.compile(r"got:\s+(sha256-[A-Za-z0-9+/=]+)")


def version_file(name: str) -> Path:
    return PKGS / name / "version.json"


def load(name: str) -> dict:
    return json.loads(version_file(name).read_text())


def save(name: str, data: dict) -> None:
    version_file(name).write_text(json.dumps(data, indent=2) + "\n")


def packages_with_versions() -> list[str]:
    return sorted(p.parent.name for p in PKGS.glob("*/version.json"))


def tag_to_version(tag: str, prefix: str) -> str:
    if not tag.startswith(prefix):
        raise ValueError(f"release tag {tag!r} does not start with {prefix!r}")
    return tag[len(prefix) :]


def latest_tag(owner: str, repo: str) -> str:
    request = urllib.request.Request(
        f"https://api.github.com/repos/{owner}/{repo}/releases/latest",
        headers={"Accept": "application/vnd.github+json"},
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["tag_name"]


def archive_url(owner: str, repo: str, tag: str) -> str:
    return f"https://github.com/{owner}/{repo}/archive/refs/tags/{tag}.tar.gz"


def prefetch_hash(url: str) -> str:
    result = subprocess.run(
        ["nix", "store", "prefetch-file", "--unpack", "--json", url],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)["hash"]


def pnpm_deps_hash(name: str) -> str:
    """Build the package's web sub-derivation with a fake hash and read the real one."""
    expression = (
        "(builtins.getFlake (toString ./.)).packages.${builtins.currentSystem}."
        f"{name}.web"
    )
    result = subprocess.run(
        ["nix", "build", "--no-link", "--impure", "--expr", expression],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        raise RuntimeError("build succeeded with a fake pnpm hash; cannot read the real one")
    match = GOT_HASH.search(result.stderr)
    if match is None:
        raise RuntimeError(f"no hash in nix output:\n{result.stderr}")
    return match.group(1)


def update(name: str, check_only: bool) -> bool:
    """Return True when the package is current, False when a newer release exists."""
    data = load(name)
    source = data["source"]
    tag = latest_tag(source["owner"], source["repo"])
    version = tag_to_version(tag, source["tagPrefix"])
    if version == data["version"]:
        print(f"{name}: {version} is current")
        return True
    if check_only:
        print(f"{name}: {data['version']} -> {version} available")
        return False

    source["hash"] = prefetch_hash(archive_url(source["owner"], source["repo"], tag))
    data["version"] = version
    data["pnpmDepsHash"] = FAKE_HASH
    save(name, data)
    data["pnpmDepsHash"] = pnpm_deps_hash(name)
    save(name, data)
    print(f"{name}: updated to {version}")
    return False


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="report only, write nothing")
    parser.add_argument("packages", nargs="*", help="package names (default: all)")
    args = parser.parse_args(argv)

    names = args.packages or packages_with_versions()
    outdated = False
    for name in names:
        try:
            outdated |= not update(name, args.check)
        except (OSError, subprocess.CalledProcessError, RuntimeError, ValueError) as error:
            print(f"{name}: failed: {error}", file=sys.stderr)
            return 2
    return 1 if args.check and outdated else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
