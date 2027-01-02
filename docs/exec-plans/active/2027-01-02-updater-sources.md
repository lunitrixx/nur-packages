# Updater: the sources of the remaining packages

Agent profile: claude-haiku
Status: running

## 1. Goal and non-goals

Owner, 2027-01-02: every package has a `version.json` and stays current through `scripts/updater`. The packages of the next waves have
sources the updater cannot read yet. This branch adds them, with tests, before those packages are written.

Goal: `scripts/updater` can follow each source kind below, verified against a recorded response in a unit test, and the existing packages
stay unchanged (`--check` of every current package gives the same result as on `main`).

Non-goals: packages themselves, workflow changes, a dependency outside the Python standard library.

## 2. Current state (2027-01-02)

- `scripts/updater/index.py` knows `manual`, `page-regex` and `github-release` (with `checksums` as a literal asset name, `platforms`,
  release lines and the dependency hashes of pull request 18). `verify.py` checks hashes.
- Needs found by the package agents and the master plan (headfirst-core, platform consolidation, phase 4):
  1. traefik: `checksums` names a per-version file (`traefik_v{version}_checksums.txt`), and the source archive
     `traefik-v{version}.src.tar.gz` is not in that manifest. The GitHub release API gives each asset a `digest` (`sha256:...`).
  2. velociraptor: digests from the GitHub API (same `digest` field).
  3. forgejo-mcp, meshcentral: the npm registry as source (`https://registry.npmjs.org/<name>`, `dist-tags.latest`, `dist.integrity`).
  4. cipp, timescaledb-toolkit-pg18: several components with their own versions in one `version.json`.
  5. elasticsearch: vendor downloads with a published `.sha512` file next to each archive.

## 3. Research

Read `scripts/updater/index.py`, `verify.py`, both test files, `docs/PACKAGING.md`, and the `version.json` of every package. For each need of
section 2 read the real response once (GitHub release API of traefik and velociraptor, the npm registry for forgejo-mcp and meshcentral, the
elasticsearch download page and its `.sha512`, the cipp and timescaledb-toolkit release pages) and save a trimmed copy as a test fixture
(no token, no personal data). Write into this section per need: the response field used, the trust level (vendor manifest, registry integrity,
GitHub-computed digest), and the design choice. The old recipes of these packages are in the old repository's history; read their update
notes in `.old-package/` if present, otherwise the upstream pages.

Rejected alternatives: a hash that is not checked against anything the vendor or registry publishes; shelling out to `nix-prefetch-*` for
sources that publish a hash.

## 4. Design

- `{version}` is substituted in `checksums` (and in every asset name, as it already is for `urlTemplate`).
- `github-release` may take an asset's hash from the release API `digest` when the asset is not in a manifest; `version.json` says so
  explicitly (for example `"hashFrom": "api-digest"`), so the weaker trust is visible per package.
- `npm` source type: version from `dist-tags.latest` (or a line), hash from `dist.integrity` (SRI, sha512).
- Components: `components.<name>` with their own `source` and `version`, updated independently; the package's `version` stays the main one.
- `.sha512` next to a vendor download: `"checksumSuffix": ".sha512"` on a `page-regex` or `github-release` source.
- Each new field is documented in `docs/PACKAGING.md` with one example.

## 5. Files to touch

- `scripts/updater/index.py`, `scripts/updater/verify.py` (if needed), `scripts/updater/test_index.py`, `scripts/updater/test_verify.py`,
  `scripts/updater/fixtures/` (new, trimmed responses), `docs/PACKAGING.md`, this plan

## 6. Steps

1. Fill section 3, save the fixtures.
2. Tests first, one per need; see them fail.
3. Implement; see them pass. `python3 -m unittest discover -s scripts/updater`.
4. `python3 scripts/updater/index.py --check` for every existing package: same output as on `main`.
5. Document, run section 7, progress log, status `review`, move the plan to `completed/`, commit. Stop: no push, no pull request.

## 7. Verification

- Unit tests pass; each need of section 2 has at least one test with a fixture.
- `--check` of every existing package: unchanged against `main`.
- `nix flake check --no-build` passes (the full check is the orchestrator's).
- `git diff origin/main --stat`: only the files of section 5.

## 8. Risks and rollback

- The repository is public: fixtures carry no token, host or personal data. Rollback: revert the pull request.

## 9. Progress log

- 2027-01-02: plan written by the orchestrator (handover of the morning session; traefik agent's open question).

## 10. Open questions

None.
