# Updater: dependency hashes, platform hashes and release lines

Agent profile: claude-haiku
Status: running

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

## 10. Open questions

None.
