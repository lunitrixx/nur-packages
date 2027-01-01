#!/usr/bin/env python3
"""Keep pkgs/<name>/version.json on the newest GitHub release of its source.

Without arguments every pkgs/*/version.json is updated. Packages with a manual
source are skipped: their archive has to be downloaded by hand. With --check nothing is
written; the exit status is 1 when a newer release exists, 0 when all are current.

A source is either a GitHub release ("github-release") or a web page that names
the versions in a regular expression ("page-regex"). The second one is for
vendors that publish no release, such as a changelog page with download links.
"""

import argparse
import base64
import hashlib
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


def version_key(version: str) -> tuple[tuple[int, ...], bool]:
    """Orders versions by their numbers; a suffix such as -rc1 sorts below the bare number.

    A source that names an older release must not move a package backwards, so the
    updater compares before it writes. Suffixes are only ranked, not compared.
    """
    match = re.match(r"\d+(?:\.\d+)*", version)
    if match is None:
        raise ValueError(f"version {version!r} does not start with numbers")
    numbers = tuple(int(part) for part in match.group(0).split("."))
    return numbers, match.end() == len(version)


def is_newer(candidate: str, current: str) -> bool:
    return version_key(candidate) > version_key(current)


def append_summary(lines: list[str]) -> None:
    """Adds lines to the job summary of GitHub Actions; nothing happens outside a workflow."""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path and lines:
        with open(path, "a", encoding="utf-8") as summary:
            summary.write("\n".join(lines) + "\n")


def latest_tag(owner: str, repo: str, include_prereleases: bool = False) -> str:
    # /releases/latest skips pre-releases. A source that publishes only those
    # takes the list instead, whose first non-draft entry is the newest release.
    url = f"https://api.github.com/repos/{owner}/{repo}/releases"
    url += "?per_page=30" if include_prereleases else "/latest"
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if not include_prereleases:
        return body["tag_name"]
    for release in body:
        if not release["draft"]:
            return release["tag_name"]
    raise ValueError(f"{owner}/{repo} has no published release")


def request(url: str, user_agent: str | None = None) -> urllib.request.Request:
    # Some vendor sites answer the default Python user agent with 403.
    headers = {"User-Agent": user_agent} if user_agent else {}
    return urllib.request.Request(url, headers=headers)


def page_version(url: str, pattern: str, user_agent: str | None = None) -> str:
    """The newest version a page names: the largest first group of every match."""
    with urllib.request.urlopen(request(url, user_agent), timeout=30) as response:
        page = response.read().decode("utf-8")
    versions = {match.group(1) for match in re.finditer(pattern, page)}
    if not versions:
        raise ValueError(f"{url} names no version matching {pattern!r}")
    return max(versions, key=lambda version: tuple(int(part) for part in version.split(".")))


def file_hash(url: str, user_agent: str | None = None) -> str:
    """The SRI hash of a downloaded file as fetchurl reads it: the bytes, not an unpacked tree."""
    digest = hashlib.sha256()
    with urllib.request.urlopen(request(url, user_agent), timeout=30) as response:
        for chunk in iter(lambda: response.read(1 << 20), b""):
            digest.update(chunk)
    return "sha256-" + base64.b64encode(digest.digest()).decode()


def archive_url(owner: str, repo: str, tag: str) -> str:
    return f"https://github.com/{owner}/{repo}/archive/refs/tags/{tag}.tar.gz"


def release_asset_url(owner: str, repo: str, tag: str, name: str) -> str:
    return f"https://github.com/{owner}/{repo}/releases/download/{tag}/{name}"


def prefetch_hash(url: str, unpack: bool = True) -> str:
    command = ["nix", "store", "prefetch-file", "--json"]
    if unpack:
        command.append("--unpack")
    result = subprocess.run(
        [*command, url],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)["hash"]


def manifest_digest(manifest: str, name: str) -> str:
    """The hex digest a SHA256SUMS manifest lists for one file."""
    digests = []
    for line in manifest.splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[1].lstrip("*") == name:
            digests.append(fields[0].lower())
    if len(digests) != 1:
        raise ValueError(f"SHA256SUMS must list {name} exactly once")
    return digests[0]


def release_asset_hash(owner: str, repo: str, tag: str, asset: str, checksums: str = "SHA256SUMS") -> str:
    """The SRI hash of a release asset, which must match the release's checksum manifest."""
    with urllib.request.urlopen(release_asset_url(owner, repo, tag, checksums), timeout=30) as response:
        manifest = response.read().decode("utf-8")
    sri = prefetch_hash(release_asset_url(owner, repo, tag, asset), unpack=False)
    if base64.b64decode(sri.removeprefix("sha256-")).hex() != manifest_digest(manifest, asset):
        raise RuntimeError(f"{asset} of {tag} does not match its SHA256SUMS entry")
    return sri


def pnpm_deps_hash(name: str) -> str:
    """Build the package's web sub-derivation with a fake hash and read the real one."""
    expression = f"(builtins.getFlake (toString ./.)).packages.${{builtins.currentSystem}}.{name}.web"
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
    """Return True when the package is current, False when a newer release exists.

    A manual source has no release to follow. It is reported as skipped and counts
    as current, so the scheduled run does not fail on it.
    """
    data = load(name)
    source = data["source"]
    if source["type"] == "manual":
        print(f"{name}: manual source, not checked")
        return True
    if source["type"] == "page-regex":
        version = page_version(source["url"], source["regex"], source.get("userAgent"))
    else:
        tag = latest_tag(source["owner"], source["repo"], source.get("includePrereleases", False))
        version = tag_to_version(tag, source["tagPrefix"])
    if version == data["version"]:
        print(f"{name}: {version} is current")
        return True
    # A release that was withdrawn or a page that lists an old archive must not move the
    # package backwards: the version stays, and the run is not red for it.
    if not is_newer(version, data["version"]):
        print(f"{name}: source names {version}, not newer than {data['version']}; kept")
        return True
    if check_only:
        print(f"{name}: {data['version']} -> {version} available")
        return False

    if source["type"] == "page-regex":
        url = source["urlTemplate"].replace("{version}", version)
        source["hash"] = file_hash(url, source.get("userAgent"))
    else:
        tag = source["tagPrefix"] + version
        # A source may name a release asset instead of the tag archive. The archive has no
        # vendored submodules, so a project that needs them publishes its source as an asset.
        # The checksum manifest names the release file that lists the SHA-256 of every asset.
        checksums = source.get("checksums", "SHA256SUMS")
        if "asset" in source:
            asset = source["asset"].format(version=version)
            source["hash"] = release_asset_hash(source["owner"], source["repo"], tag, asset, checksums)
        else:
            source["hash"] = prefetch_hash(archive_url(source["owner"], source["repo"], tag))
        if "extension" in data:
            extension = data["extension"]
            extension["hash"] = release_asset_hash(source["owner"], source["repo"], tag, extension["asset"], checksums)
    data["version"] = version
    # The pnpm hash comes from a build, and that build reads the new version from disk.
    if "pnpmDepsHash" in data:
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
    failed = []
    # One package failing must not hold back the others: the job builds what changed and
    # keeps every package that builds, so an error here only marks this package.
    for name in names:
        try:
            outdated |= not update(name, args.check)
        except (OSError, subprocess.CalledProcessError, RuntimeError, ValueError) as error:
            print(f"{name}: failed: {error}", file=sys.stderr)
            failed.append(name)
    if failed:
        append_summary(["### Updater", *(f"- `{name}`: the update failed, the version stays" for name in failed)])
        return 2
    return 1 if args.check and outdated else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
