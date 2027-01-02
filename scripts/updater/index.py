#!/usr/bin/env python3
"""Keep pkgs/<name>/version.json on the newest GitHub release of its source.

Without arguments every pkgs/*/version.json is updated. Packages with a manual
source are skipped: their archive has to be downloaded by hand. With --check nothing is
written; the exit status is 1 when a newer release exists, 0 when all are current.

A source is a GitHub release ("github-release"), a web page that names the versions in a
regular expression ("page-regex") or an npm package ("npm"). The page is for vendors that
publish no release, such as a changelog page with download links. A package may also keep
further versions in "components", each with its own source, updated on its own.
"""

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKGS = ROOT / "pkgs"
# Replaces a hash that is not known yet. Nix reports the real one in the error.
FAKE_HASH = "sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
GOT_HASH = re.compile(r"got:\s+(sha256-[A-Za-z0-9+/=]+)")
# Nix attribute names: letters, digits, dashes and underscores, joined by dots. Empty means the package.
ATTRIBUTE_PATH = re.compile(r"(?:[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*)*)?")
# GitHub returns at most 100 releases a page. A line is searched up to this many pages; the
# unauthenticated API allows 60 requests an hour, so the bound also caps the cost of a run.
RELEASES_PER_PAGE = 100
MAX_RELEASE_PAGES = 5
# The checksum file a vendor publishes next to an archive, and the algorithm it names.
CHECKSUM_SUFFIXES = {".sha256": "sha256", ".sha512": "sha512"}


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


def github_json(url: str):
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def latest_tag(owner: str, repo: str, include_prereleases: bool = False) -> str:
    # /releases/latest skips pre-releases. A source that publishes only those
    # takes the list instead, whose first non-draft entry is the newest release.
    url = f"https://api.github.com/repos/{owner}/{repo}/releases"
    url += "?per_page=30" if include_prereleases else "/latest"
    body = github_json(url)
    if not include_prereleases:
        return body["tag_name"]
    for release in body:
        if not release["draft"]:
            return release["tag_name"]
    raise ValueError(f"{owner}/{repo} has no published release")


def on_line(version: str, line: str) -> bool:
    """Whether a version belongs to a line such as 1.30: its leading numbers start with the line's.

    The comparison is by numbers, not text, so 1.3 does not take 1.30.x.
    """
    match = re.match(r"\d+(?:\.\d+)*", version)
    if match is None:
        return False
    numbers = tuple(int(part) for part in match.group(0).split("."))
    wanted = tuple(int(part) for part in line.split("."))
    return numbers[: len(wanted)] == wanted


def line_tag(owner: str, repo: str, prefix: str, line: str, include_prereleases: bool = False) -> str:
    """The newest release tag of one version line, for example 1.30 for 1.30.x.

    The release list is not ordered by version, so every page up to the bound is read and the
    highest matching version wins. A list that runs out of pages without a match is an error.
    """
    if not re.fullmatch(r"\d+(?:\.\d+)*", line):
        raise ValueError(f"line {line!r} must be numbers such as 1.30")
    candidates = []
    for page in range(1, MAX_RELEASE_PAGES + 1):
        releases = github_json(
            f"https://api.github.com/repos/{owner}/{repo}/releases?per_page={RELEASES_PER_PAGE}&page={page}"
        )
        for release in releases:
            if release["draft"] or (release["prerelease"] and not include_prereleases):
                continue
            tag = release["tag_name"]
            if not tag.startswith(prefix):
                continue
            version = tag[len(prefix) :]
            if on_line(version, line):
                candidates.append((version_key(version), tag))
        if len(releases) < RELEASES_PER_PAGE:
            break
    if not candidates:
        raise ValueError(
            f"{owner}/{repo} has no release on line {line} in the newest {MAX_RELEASE_PAGES * RELEASES_PER_PAGE} releases"
        )
    return max(candidates)[1]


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


def file_hash(url: str, user_agent: str | None = None, algorithm: str = "sha256") -> str:
    """The SRI hash of a downloaded file as fetchurl reads it: the bytes, not an unpacked tree."""
    if algorithm not in CHECKSUM_SUFFIXES.values():
        raise ValueError(f"hash algorithm {algorithm!r} is not one of {sorted(CHECKSUM_SUFFIXES.values())}")
    digest = hashlib.new(algorithm)
    with urllib.request.urlopen(request(url, user_agent), timeout=30) as response:
        for chunk in iter(lambda: response.read(1 << 20), b""):
            digest.update(chunk)
    return f"{algorithm}-" + base64.b64encode(digest.digest()).decode()


def sri_hex(sri: str) -> str:
    return base64.b64decode(sri.split("-", 1)[1]).hex()


def checksum_file_hash(url: str, suffix: str, user_agent: str | None = None) -> str:
    """The SRI hash of a download, which must match the checksum file published next to it.

    The suffix names the algorithm. The checksum file is read before the archive, so a suffix
    that names no algorithm fails without a download.
    """
    algorithm = CHECKSUM_SUFFIXES.get(suffix)
    if algorithm is None:
        raise ValueError(f"checksumSuffix {suffix!r} is not one of {sorted(CHECKSUM_SUFFIXES)}")
    with urllib.request.urlopen(request(url + suffix, user_agent), timeout=30) as response:
        manifest = response.read().decode("utf-8")
    expected = manifest_digest(manifest, urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])
    sri = file_hash(url, user_agent, algorithm)
    if sri_hex(sri) != expected:
        raise RuntimeError(f"{url} does not match its {suffix} file")
    return sri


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


def release_digests(owner: str, repo: str, tag: str) -> dict[str, str]:
    """The sha256 hex digest GitHub records for each asset of a release.

    GitHub computes it when an asset is uploaded. The vendor publishes no statement of its own
    for such an asset, so the updater checks each download against this value and nothing else.
    """
    release = github_json(
        f"https://api.github.com/repos/{owner}/{repo}/releases/tags/{urllib.parse.quote(tag, safe='')}"
    )
    digests = {}
    for asset in release.get("assets", []):
        digest = asset.get("digest")
        if digest is None:
            continue
        algorithm, _, value = digest.partition(":")
        if algorithm != "sha256":
            raise ValueError(f"{asset['name']} of {tag} has a {algorithm} digest, not sha256")
        digests[asset["name"]] = value
    return digests


def release_digest_hash(owner: str, repo: str, tag: str, asset: str) -> str:
    digests = release_digests(owner, repo, tag)
    if asset not in digests:
        raise ValueError(f"{asset} of {tag} has no digest in the release API")
    sri = prefetch_hash(release_asset_url(owner, repo, tag, asset), unpack=False)
    if sri_hex(sri) != digests[asset]:
        raise RuntimeError(f"{asset} of {tag} does not match its GitHub digest")
    return sri


def release_hash(source: dict, owner: str, repo: str, tag: str, asset: str, version: str) -> str:
    """The SRI hash of one release asset, checked the way its source names it.

    hashFrom and checksums exclude each other: a manifest that lists the asset is the vendor's own
    statement, and the API digest is the one GitHub computed, so a source names one of them.
    """
    mode = source.get("hashFrom")
    if mode not in (None, "api-digest"):
        raise ValueError(f"hashFrom {mode!r} is not api-digest")
    if mode == "api-digest":
        if "checksums" in source or "checksumSuffix" in source:
            raise ValueError("hashFrom api-digest takes no checksums and no checksumSuffix")
        return release_digest_hash(owner, repo, tag, asset)
    if "checksumSuffix" in source:
        if "checksums" in source:
            raise ValueError("checksums and checksumSuffix both name a checksum; name one")
        return checksum_file_hash(release_asset_url(owner, repo, tag, asset), source["checksumSuffix"])
    checksums = source.get("checksums", "SHA256SUMS").format(version=version)
    return release_asset_hash(owner, repo, tag, asset, checksums)


def npm_document(package: str) -> dict:
    """The registry document of a package: its dist-tags and each version with its dist block.

    The registry takes the slash of a scoped name as %2F, so @scope/name is escaped.
    """
    url = f"https://registry.npmjs.org/{urllib.parse.quote(package, safe='@')}"
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def pick_npm_version(document: dict, source: dict) -> str:
    """The version an npm source names: a dist-tag, or the newest version of a line.

    A name that was unpublished keeps its document but loses its versions; it is an error here,
    not a version to write.
    """
    package = source["package"]
    versions = document.get("versions") or {}
    if not versions:
        raise ValueError(f"npm package {package} publishes no version")
    if "line" in source:
        if "distTag" in source:
            raise ValueError(f"{package}: line and distTag both pick a version; name one")
        line = source["line"]
        if not re.fullmatch(r"\d+(?:\.\d+)*", line):
            raise ValueError(f"line {line!r} must be numbers such as 1.3")
        include = source.get("includePrereleases", False)
        candidates = [v for v in versions if on_line(v, line) and (include or version_key(v)[1])]
        if not candidates:
            raise ValueError(f"npm package {package} has no version on line {line}")
        return max(candidates, key=version_key)
    tag = source.get("distTag", "latest")
    tags = document.get("dist-tags") or {}
    if tag not in tags:
        raise ValueError(f"npm package {package} has no dist-tag {tag!r}")
    return tags[tag]


def npm_version(source: dict) -> str:
    return pick_npm_version(npm_document(source["package"]), source)


def npm_integrity(package: str, version: str) -> str:
    """The SRI sha512 the registry computed for one version's tarball; npm checks the same value."""
    entry = (npm_document(package).get("versions") or {}).get(version)
    if entry is None:
        raise ValueError(f"npm package {package} has no version {version}")
    integrity = (entry.get("dist") or {}).get("integrity", "")
    if not integrity.startswith("sha512-"):
        raise ValueError(f"npm package {package} {version} has no sha512 integrity")
    return integrity


def dependency_hash(name: str, path: str) -> str:
    """Build the package's attribute at path with a fake hash and read the real one from the error.

    An empty path is the package itself. The path is spliced into a Nix expression, so it must
    be a plain attribute path.
    """
    if not ATTRIBUTE_PATH.fullmatch(path):
        raise ValueError(f"dependency path {path!r} is not an attribute path")
    attribute = f"{name}.{path}" if path else name
    expression = f"(builtins.getFlake (toString ./.)).packages.${{builtins.currentSystem}}.{attribute}"
    result = subprocess.run(
        ["nix", "build", "--no-link", "--impure", "--expr", expression],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        raise RuntimeError(f"{attribute} built with a fake hash; cannot read the real one")
    match = GOT_HASH.search(result.stderr)
    if match is None:
        raise RuntimeError(f"no hash in nix output:\n{result.stderr}")
    return match.group(1)


def pnpm_deps_hash(name: str) -> str:
    return dependency_hash(name, "web")


def source_version(source: dict) -> str:
    """The newest version a source names. A manual source has none, so the caller never asks it."""
    if source["type"] == "page-regex":
        return page_version(source["url"], source["regex"], source.get("userAgent"))
    if source["type"] == "npm":
        return npm_version(source)
    if "line" in source:
        tag = line_tag(
            source["owner"],
            source["repo"],
            source["tagPrefix"],
            source["line"],
            source.get("includePrereleases", False),
        )
    else:
        tag = latest_tag(source["owner"], source["repo"], source.get("includePrereleases", False))
    return tag_to_version(tag, source["tagPrefix"])


def fetch_source_hashes(name: str, source: dict, version: str, extension: dict | None = None) -> None:
    """Writes the hashes of one version into its source, and into the extension when it is given.

    Every hash of a source with several assets is read before the first is written, so a failed
    download leaves the source as it was.
    """
    if source["type"] == "npm":
        source["hash"] = npm_integrity(source["package"], version)
        return
    if source["type"] == "page-regex":
        url = source["urlTemplate"].replace("{version}", version)
        if "checksumSuffix" in source:
            source["hash"] = checksum_file_hash(url, source["checksumSuffix"], source.get("userAgent"))
        else:
            source["hash"] = file_hash(url, source.get("userAgent"))
        return
    owner, repo = source["owner"], source["repo"]
    tag = source["tagPrefix"] + version
    if "platforms" in source:
        # A source names one asset or a set of platforms, never both.
        if "asset" in source:
            raise ValueError(f"{name}: source names both asset and platforms")
        hashes = {
            system: release_hash(source, owner, repo, tag, platform["asset"].format(version=version), version)
            for system, platform in source["platforms"].items()
        }
        for system, sri in hashes.items():
            source["platforms"][system]["hash"] = sri
    elif "asset" in source:
        # A source may name a release asset instead of the tag archive. The archive has no
        # vendored submodules, so a project that needs them publishes its source as an asset.
        source["hash"] = release_hash(source, owner, repo, tag, source["asset"].format(version=version), version)
    else:
        source["hash"] = prefetch_hash(archive_url(owner, repo, tag))
    if extension is not None:
        extension["hash"] = release_hash(source, owner, repo, tag, extension["asset"], version)


def update(name: str, check_only: bool) -> bool:
    """Return True when nothing is newer, False when a newer release exists or was written.

    The package and each of its components are checked on their own. A manual source has no
    release to follow: it is reported as skipped and counts as current, so the scheduled run
    does not fail on it.
    """
    data = load(name)
    blocks = [(name, data), *((f"{name}.{key}", block) for key, block in data.get("components", {}).items())]
    pending = []
    for label, block in blocks:
        source = block["source"]
        if source["type"] == "manual":
            print(f"{label}: manual source, not checked")
            continue
        version = source_version(source)
        if version == block["version"]:
            print(f"{label}: {version} is current")
            continue
        # A release that was withdrawn or a page that lists an old archive must not move the
        # package backwards: the version stays, and the run is not red for it.
        if not is_newer(version, block["version"]):
            print(f"{label}: source names {version}, not newer than {block['version']}; kept")
            continue
        if check_only:
            print(f"{label}: {block['version']} -> {version} available")
        pending.append((label, block, version))
    if check_only or not pending:
        return not pending

    # When any hash fails, version.json goes back to what it was: the package keeps its old
    # versions and never holds a fake or half-updated hash.
    original = version_file(name).read_text()
    try:
        for label, block, version in pending:
            is_package = block is data
            fetch_source_hashes(label, block["source"], version, data.get("extension") if is_package else None)
            block["version"] = version
        save(name, data)
        if any(block is data for _, block, _ in pending):
            # The hashes below come from builds, and those builds read the new version from disk.
            if "pnpmDepsHash" in data:
                data["pnpmDepsHash"] = FAKE_HASH
                save(name, data)
                data["pnpmDepsHash"] = pnpm_deps_hash(name)
            # Each path is built in turn with its fake hash on disk. One build may need an earlier
            # hash to be real already, so the paths are not built in parallel.
            for path in list(data.get("dependencyHashes", {})):
                data["dependencyHashes"][path] = FAKE_HASH
                save(name, data)
                data["dependencyHashes"][path] = dependency_hash(name, path)
            save(name, data)
    except Exception:
        version_file(name).write_text(original)
        raise
    for label, _, version in pending:
        print(f"{label}: updated to {version}")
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
