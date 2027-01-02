# Updater: dependency hashes, platform hashes and release lines

Agent profile: claude-haiku
Status: done

## 1. Goal and non-goals

Owner, 2027-01-02 (spelling corrected): "Die Pakete müssen alle eine version.json haben, also an das neue Repo angepasst werden."
About 40 packages follow, each in its own branch. Many need more than `scripts/updater` can do today.

Goal: `scripts/updater` can update a package that has

1. dependency hashes: `vendorHash` (Go), `npmDepsHash` (npm), `cargoHash` (Rust), beside the existing `pnpmDepsHash`;
2. one source file per platform, each with its own hash;
3. a release line: a `github-release` source that follows only the tags of one line, for example 1.30.x.

Non-goals: new packages, a change of an existing package, a workflow change. No push and no pull request: the orchestrator does both.

## 2. Current state (2027-01-02)

- `scripts/updater/index.py`: source types `github-release`, `page-regex`, `manual`; `pnpm_deps_hash` builds the sub-derivation `web` with
  a fake hash and reads the real one from the error. `latest_tag` takes `/releases/latest`, which belongs to the newest line.
- `scripts/updater/verify.py` builds what changed and restores what fails.
- The packages that follow are in `.old-package/` of this worktree (untracked, never commit it and never name its origin). In their
  recipes there are 25 `vendorHash`, 12 `npmDepsHash` and 3 `cargoHash`; `pkgs/upstreams.toml` lists their update sources.

## 3. Research

Read both scripts with their tests, `docs/PACKAGING.md`, and in `.old-package/` the recipes of netbird, crowdsec, xpipe, elasticsearch,
velociraptor, cipp, forgejo-mcp and timescaledb-toolkit-pg18. They show a hash in the main derivation, one in a sub-derivation, hashes per
platform, and a toolchain with its own version. Write down in this section which of them the design below covers, and what stays open.

What the recipes need, and what the design covers (checked by reading the recipes, 2027-01-02):

- netbird (`buildGoModule` with `vendorHash`, `fetchPnpmDeps` with its own hash), crowdsec (`vendorHash`), forgejo-mcp (`npmDepsHash`),
  velociraptor (`npmDepsHash` of its web UI, `vendorHash` of a second derivation): covered by `dependencyHashes`. A hash in a
  sub-derivation is named by its attribute path, and `vendorHash` is read through the `goModules` path of `buildGoModule`. Whether
  `goModules` is exposed as an attribute is verified in step 2 with the Go package.
- xpipe (one portable tarball per architecture, each with its own hash): covered by `source.platforms`. Checked with `gh api` on
  release 25.4: the tarballs `xpipe-portable-linux-<arch>.tar.gz` exist and the manifest is named `sha256sums.txt` (lowercase), so
  the source sets `checksums` to that name.
- Not covered, stays open: elasticsearch (tarballs on artifacts.elastic.co, published with sha512 files, no GitHub release);
  velociraptor's per-asset digests come from the GitHub API, not from a manifest; forgejo-mcp's tarball comes from the npm registry
  (sha512, not a GitHub source); cipp (three components, one version each, bumped together); timescaledb-toolkit-pg18 (two
  different upstream versions in one package, each with `cargoHash`).
- Not covered by a design decision: a `version.json` that holds several versions. One `source` per package stays the rule.

Rejected alternative: `nix-update`. It edits Nix files, while versions and hashes here stand only in `version.json`, and the scripts of this
repository use the Python standard library only.

## 4. Design

- `version.json` gets an optional object `dependencyHashes`. The key is the attribute path inside the package whose build reports the hash,
  the value the hash. An empty path means the package itself. The package reads the same entry. Example:

  ```json
  "dependencyHashes": {
    "goModules": "sha256-...",
    "web.npmDeps": "sha256-..."
  }
  ```

  The updater writes the fake hash, builds `<package>.<path>` and reads the real hash, one path after the other.
- `pnpmDepsHash` keeps working unchanged, so muscriptor does not change.
- `source.platforms` maps a Nix system to the asset name and hash. All hashes are written together or not at all.
- `source.line`, for example `"1.30"`, limits `github-release` to tags of that line. The updater then reads the list of releases, pages
  through it up to a fixed bound, ignores drafts and, unless `includePrereleases` is set, pre-releases, and takes the highest version. A line never
  matches another one by accident: `1.3` must not match `1.30`.
- If a hash cannot be read, `version.json` is written back as it was and the package is reported as failed.
- The fields are documented in `docs/PACKAGING.md`, section "Source, version and hashes".

## 5. Files to touch

- `scripts/updater/index.py`, `scripts/updater/test_index.py`
- `scripts/updater/verify.py`, `scripts/updater/test_verify.py` only if a test shows the need
- `docs/PACKAGING.md`, this plan

## 6. Steps

Tests first in each step; a step is done when its new tests failed before the change and pass after it.

1. `source.line`, with tests for 1.3 against 1.30, drafts, pre-releases, a second page, and no match.
2. `dependencyHashes`, with tests for one path, two paths, the empty path, a build that succeeds with the fake hash, and a failed read that
   restores the file.
3. `source.platforms`, with tests for two platforms and a failed download of the second one.
4. Documentation. Then run section 7, enter the results in the progress log, commit, and set the status to `review`. Stop there.

## 7. Verification

- `python3 -m unittest discover -s scripts/updater`: succeeds.
- `python3 scripts/updater/index.py --check`: every existing package gives the same line as on `main`.
- One real run of `dependencyHashes` with a small Go package in a temporary copy of the repository, not committed: the updater finds the hash that
  the package needs. The command and its output stand in the progress log.
- `nix flake check`: succeeds. `git diff main --stat` shows only the files of section 5.

## 8. Risks and rollback

- A wrong hash cannot reach a user: `verify.py` builds each changed package before it is merged.
- The GitHub API limits requests without a token to 60 per hour. Tests never use the network.
- Rollback: revert the pull request; no existing package uses the new fields.

## 9. Progress log

- 2027-01-02: plan written.
- 2027-01-02, step 1 (`source.line`): ten tests in `ReleaseLine` failed before the change (no `line_tag`). Added `line_tag`,
  `on_line` (compares numbers, so 1.3 does not take 1.30.x) and `github_json`, which `latest_tag` now shares. 100 releases a page,
  at most 5 pages. Drafts and pre-releases skipped as specified. Tests green.
- 2027-01-02, step 2 (`dependencyHashes`): ten tests failed before the change. Added `dependency_hash(name, path)`, which checks the
  path against an attribute-path pattern; `pnpm_deps_hash` now calls it with `web`, so `pnpmDepsHash` behaves as before. `update()`
  writes `version.json` back as it was on any failure. Tests green.
- 2027-01-02, step 3 (`source.platforms`): three tests failed before the change (the check-mode test passed already, since check mode
  downloads nothing). All hashes are read before any is written. Tests green.
- 2027-01-02, step 4: `docs/PACKAGING.md` documents the three fields. Section 3 of this plan now states which recipes the design covers.
  The xpipe claim was checked with `gh api` on release 25.4: the portable tarballs exist per architecture and the manifest is
  `sha256sums.txt`.
- 2027-01-02, verification:
  - `python3 -m unittest discover -s scripts/updater -p 'test_*.py'`: 73 tests OK. `scripts/list`: 5 OK.
  - `python3 scripts/updater/index.py --check`: the same output as on `main` (five current, serum2 manual, exit 0).
  - Real run of `dependencyHashes` in a temporary copy in the scratchpad, not committed. Package `demo` is gojq, a Go CLI with real
    modules, with `vendorHash` read as `dependencyHashes.goModules` by `buildGoModule`. `python3 scripts/updater/index.py demo` moved
    `0.12.21` to `0.12.22`, wrote the source hash, and read `goModules` from Nix's error (`sha256-sb6FOZ8Yp15d1V/EwpteH0seLZAlRguVX+8DRX+3noI=`).
    `nix build .#demo` then built the package. The binary prints `gojq 0.12.22` and `gojq '.a | add'` gives `3`.
  - Failure run in the same copy: `dependencyHashes` named `noSuchAttribute`. The updater reported the package as failed (exit 2), and
    `version.json` was unchanged.
  - `nix develop --command treefmt --fail-on-change`: clean, after one formatting pass over `index.py` and `test_index.py`.
  - `nix flake check`: exit 0, "all checks passed". The log is in the scratchpad.
  - `nix build` of `checks.x86_64-linux.{formatting,readme-current,scripts-unit-tests}`: all three built.
  - Not run: a second real run for `dependencyHashes` with a nested path, and for `source.platforms` and `source.line` against live
    releases. Their behaviour is covered by the unit tests only.
  - The repository has no changelog directory, so no changelog fragment was written.
  - No reviewer subagent was available in this session.
- 2027-01-02, review: `line_tag` and the platform hashes were run against live releases: nginx 1.30 gives `release-1.30.9`, line 1.3 is refused,
  traefik 3 gives `v3.8.3`, and both xpipe 25.6 tarballs give their hash from `sha256sums.txt`.

## 10. Open questions

- For the owner: the recipes listed as "not covered" in section 3 (elasticsearch, velociraptor's per-asset digests, forgejo-mcp's npm
  tarball, cipp, timescaledb-toolkit-pg18) need their own design. Should they be planned next, or does the owner want to keep them
  on manual sources? Not blocking this work.
