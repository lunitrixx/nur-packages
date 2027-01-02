# Updater: the sources of the remaining packages

Agent profile: claude-haiku
Status: review

## 1. Goal and non-goals

Owner, 2027-01-02: every package has a `version.json` and stays current through `scripts/updater`. The packages of the next waves have
sources the updater cannot read yet. This branch adds them, with tests, before those packages are written.

Goal: `scripts/updater` can follow each source kind below, verified against a recorded response in a unit test, and the existing packages
stay unchanged (`--check` of every current package gives the same result as on `main`).

Non-goals: packages themselves, workflow changes, a dependency outside the Python standard library.

## 2. Current state (2027-01-02)

- `scripts/updater/index.py` knows `manual`, `page-regex` and `github-release` (with `checksums` as a literal asset name, `platforms`,
  release lines and the dependency hashes of pull request 18). `verify.py` checks hashes.
- Needs found by the package agents and the owner's packaging plan:
  1. traefik: `checksums` names a per-version file (`traefik_v{version}_checksums.txt`), and the source archive
     `traefik-v{version}.src.tar.gz` is not in that manifest. The GitHub release API gives each asset a `digest` (`sha256:...`).
  2. velociraptor: digests from the GitHub API (same `digest` field).
  3. forgejo-mcp, meshcentral: the npm registry as source (`https://registry.npmjs.org/<name>`, `dist-tags.latest`, `dist.integrity`).
  4. cipp, timescaledb-toolkit-pg18: several components with their own versions in one `version.json`.
  5. elasticsearch: vendor downloads with a published `.sha512` file next to each archive.

## 3. Research

Checked 2027-01-02 against the live endpoints (GitHub REST API, npm registry, artifacts.elastic.co, elastic.co download page).
Trimmed copies of the responses are in `scripts/updater/fixtures/` (no token, no host, no personal data); each file is named in
the test that reads it.

- traefik (`traefik/traefik`, latest v3.8.3): `traefik_v3.8.3_checksums.txt` lists the binary archives only. The source archive
  `traefik-v3.8.3.src.tar.gz` is not in it (`fixtures/traefik-3.8.3-checksums.txt`, `fixtures/traefik-release.json`). The release API
  gives every asset a `digest` field (`sha256:<hex>`, `fixtures/traefik-release.json`). Trust: the digest is computed by GitHub when the
  asset is uploaded; the vendor publishes no signed statement for it. Design: `"hashFrom": "api-digest"` on that source, the
  `checksums` name carries `{version}` (`traefik_v{version}_checksums.txt`) for the binaries.
- velociraptor (`Velocidex/velociraptor`, latest v0.77.6): the release has no checksum file, only `.gz` and `.sig` assets
  (`fixtures/velociraptor-release.json`). The `.sig` files are not verified by the updater. Trust: GitHub digest, as for traefik.
  Design: `"hashFrom": "api-digest"` with `platforms`. Note: the repository is `Velocidex/velociraptor`; `velocitraptor` gives 404.
- meshcentral (npm `meshcentral`, dist-tags `latest` 1.3.3, `stable` 1.3.1): `versions.<v>.dist.integrity` is an SRI `sha512-`
  string computed by the registry at publish (`fixtures/meshcentral-packument.json`). The registry also lists npm signatures; the
  updater does not verify them. Trust: registry integrity, the same value npm itself checks. Design: `"type": "npm"`, version from
  `dist-tags.<distTag>` (default `latest`) or from `line`, hash from `dist.integrity` of that version. No download is needed.
- forgejo-mcp (npm `forgejo-mcp`): the name is unpublished. The registry answers with `time.unpublished` and no `versions` and no
  `dist-tags` (`fixtures/forgejo-mcp-unpublished.json`). An npm source cannot follow it. See section 10.
- elasticsearch (page `https://www.elastic.co/downloads/elasticsearch`, archives on `artifacts.elastic.co`): each archive has a
  `.sha512` file next to it, `<sha512 hex>  <file name>` (`fixtures/elasticsearch-9.6.0-linux-x86_64.tar.gz.sha512`). The page
  embeds the download entries as JSON with the `url` and `hash_url` of each file (`fixtures/elasticsearch-download-page.txt`). The
  newest 9.x on the page is 9.6.0 and its `.sha512` answers 200. Trust: a checksum the vendor publishes on the same host as the
  archive; it is not a signature, and the `.asc` file is not checked. Design: `"checksumSuffix": ".sha512"` on `page-regex`, read
  with the archive, compared, and the SRI is written as `sha512-...`; nixpkgs `fetchurl` takes that hash.
- cipp (`KelvinTegelaar/CIPP`, latest v10.7.0): release tags `v<version>`, no assets, so the tag archive is the source
  (`fixtures/cipp-releases.json`). The package's components are not known yet; see section 10.
- timescaledb-toolkit (`timescale/timescaledb-toolkit`, latest 1.30.0): tags have no prefix (`tagPrefix` `""`), no assets
  (`fixtures/timescaledb-toolkit-releases.json`).
- `nix store prefetch-file --hash-type sha512 --json <url>` returns `{"hash":"sha512-..."}` (nix 2.35.6), so the updater
  can write a sha512 SRI without a separate download.

Rejected alternatives:
- A hash that nothing publishes: the GitHub digest is used only after the download is compared with it, and the `.sha512` only
  after the archive bytes are compared with it. An unchecked hash would be the fake-trust case the design rules out.
- Shelling out to `nix-prefetch-*` for sources that publish a hash: the updater already has `prefetch_hash` and does not need more
  tools.
- Reading `dist.tarball` and downloading the tarball for npm: the registry integrity is enough and saves a download of up to a few
  hundred megabytes per update.

## 4. Design

Decisions, as built:

- `{version}` is substituted in `checksums` (and in every asset name, as before). A manifest named per version is
  therefore read from the release of the new version.
- `hashFrom: "api-digest"` on a `github-release` source: the hash of each asset comes from the release API `digest`
  (`sha256:<hex>`), and the download is compared with it before the hash is written. `checksums` and `checksumSuffix`
  are refused together with it. The trust level is stated in the file and in `docs/PACKAGING.md`.
- `checksumSuffix` (`.sha256` or `.sha512`): the checksum file next to the archive is read, the archive is downloaded
  with `file_hash(url, ua, algorithm)`, and the two are compared. Works on `page-regex` and on a `github-release`
  asset. It excludes `checksums`. The algorithm is the suffix; no other algorithm is accepted.
- `npm` source: `distTag` (default `latest`) or `line` (bare versions by default, prereleases only with
  `includePrereleases`) picks the version; `dist.integrity` of that version is the hash. The registry document is read
  twice when a version moves (once for the version, once for the integrity of that version); the second read is of a
  fixed version, so a tag that moves in between cannot pair a version with another hash.
- `components.<name>`: each component is a block with its own `version` and `source`. `update()` checks the package
  and its components in one pass and writes all changed blocks in one save. `dependencyHashes` and `pnpmDepsHash` are
  recomputed only when the package's own version moves, as before; a component that moves alone leaves them as they
  are, and `verify.py` builds the package, which catches a stale one.
- A failure in any block restores `version.json` to the text it had (as before).
- Rejected: a hash that no vendor or registry publishes (an unchecked download); `nix-prefetch-*` shelled out for
  sources that publish a hash; downloading the npm tarball to hash it (the registry integrity is enough).

## 5. Files to touch

- `scripts/updater/index.py`: `file_hash` takes an algorithm; `checksum_file_hash`, `release_digests`,
  `release_digest_hash`, `release_hash`, the npm functions (`npm_document`, `pick_npm_version`, `npm_version`,
  `npm_integrity`), `source_version` and `fetch_source_hashes` (split out of `update`), and `update` with components.
- `scripts/updater/verify.py`: not changed. It already builds every package whose `version.json` changed.
- `scripts/updater/test_index.py`: tests for each need of section 2 and for the rules of section 4.
- `scripts/updater/fixtures/`: trimmed responses of section 3 (traefik, velociraptor, meshcentral, forgejo-mcp,
  Elasticsearch, CIPP, timescaledb-toolkit).
- `docs/PACKAGING.md`: the new fields, one example each.
- `docs/exec-plans/active/2027-01-02-updater-sources.md`: this plan; moved to `completed/` when done.

## 6. Steps

1. Fill section 3, save the fixtures. Done.
2. Tests first, one per need; see them fail. Done: 111 tests, 31 of them failing before the implementation.
3. Implement; see them pass. `python3 -m unittest discover -s scripts/updater`. Done: 115 tests pass (four more
   tests for the release-asset hash modes were added after the implementation, and pass).
4. `python3 scripts/updater/index.py --check` for every existing package: same output as on `main`. Done: the output
   before and after the change is identical (nine packages, all "current" or "manual source").
5. Document, run section 7, progress log, status `review`, move the plan to `completed/`, commit. Stop: no push, no
   pull request.

## 7. Verification

- Unit tests pass; each need of section 2 has at least one test with a fixture. `python3 -m unittest discover -s scripts/updater -p 'test_*.py'`: 115 tests, OK.
- `--check` of every existing package: unchanged against `main`.
- `nix flake check --no-build` passes (includes `formatting` and `readme-current`): "all checks passed!".
- `git diff origin/main --stat`: only the files of section 5.
- Live reads, not tests: the npm, Elasticsearch, CIPP, toolkit and velociraptor readers gave the values of their fixtures,
  and the traefik source archive through its API digest was downloaded and matched (`sha256-nRb74...`).

## 8. Risks and rollback

- The repository is public: fixtures carry no token, host or personal data. Rollback: revert the pull request.

## 9. Progress log

- 2027-01-02: plan written by the orchestrator (handover of the morning session; traefik agent's open question).
- 2027-01-02: section 3 researched against the live endpoints; fixtures saved in `scripts/updater/fixtures/`.
  The npm name `forgejo-mcp` is unpublished (section 3, section 10).
- 2027-01-02: tests written first; 31 of 111 failed before the implementation.
- 2027-01-02: implemented `hashFrom`, `checksums` with `{version}`, `checksumSuffix`, `type: npm`, `components`;
  `--check` of the existing packages unchanged; `nix flake check --no-build` passes; `PACKAGING.md` documents the fields.
- 2027-01-02: `ruff format` applied to the updater. `ruff check` reports style findings (SIM117, PLW1510) that the
  repository's own checks do not run and that the files already had before this change; not changed.
- 2027-01-02: no reviewer agent was among the tools of this session; the review of the diff was done by the author.

## 10. Open questions

These do not block this branch: the updater supports each source kind. They decide the packages that use them.

1. forgejo-mcp: the npm name `forgejo-mcp` is unpublished (the registry has no version and no dist-tag). Which source does
   the package use: a different npm name (for example `@wyattjoh/forgejo-mcp`, `@ric_/forgejo-mcp`), a GitHub or Codeberg
   release, or a build from a git tag? Answer: the owner of the forgejo-mcp package (the orchestrator, for the wave that
   adds it).
2. cipp and timescaledb-toolkit-pg18: which components does each need, with which source? CIPP publishes tags on
   `KelvinTegelaar/CIPP` and no assets; the component names and their repositories are not in this repository yet.
   Answer: the package agents of those two packages, before they write `components`.
