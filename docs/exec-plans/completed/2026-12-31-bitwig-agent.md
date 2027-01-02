# Package Bitwig Agent (CLI, MCP server and controller extension)

Agent profile: claude-haiku
Status: review

## 1. Goal and non-goals

Owner, 2026-12-31: "es fehlt noch der mcp den ich auf windows genutzt habe der ging
<workstation path>/BitwigAgent.bwextension welcher was das? den musst du hier auch
installieren".

The tool is Bitwig Agent (https://github.com/BANANASJIM/bitwig-agent, MIT). It has two halves that must be the
same version: a Bitwig controller extension (`BitwigAgent.bwextension`, Java) and a Python package with the CLI
`bitwig-agent`, the MCP server `bitwig-agent-mcp` and the installer `bitwig-agent-install`.

Goal: package `bitwig-agent` 0.10.3 in this repository so that one derivation provides the three commands and the
matching extension file at `$out/share/bitwig-agent/BitwigAgent.bwextension`, exposed through `default.nix` and
`overlays.default` like `muscriptor`.

Acceptance criteria (traced to the quote): the commands run from the package, the extension file in the package is
byte-identical to the upstream release asset of the same version, the package builds in the restricted NUR
evaluation, and the updater keeps the Python package and the extension on the same version.

Non-goals:

- Installing it on a host, placing the extension, or registering the MCP server. That is the plan for the owner's system configuration
  `docs/exec-plans/active/2026-12-31-bitwig-agent-mcp.md` on branch `feat/bitwig-agent-mcp`, merged after this one.
- The `analysis` extra (`music21`): not in nixpkgs (measured 2026-12-31). Without it `project analyze` skips harmony
  and `song view` reports chords as unknown (upstream `INSTALL.md`). Packaging music21 is a later plan if wanted.
- Building the Java extension from source. See Research.
- Running `bitwig-agent-install`: it writes into the user's Bitwig directory and downloads at runtime.

## 2. Current state (2026-12-31)

- Upstream latest release: `v0.10.3`, published 2026-12-27, marked pre-release. Assets: `BitwigAgent.bwextension`,
  `bitwig_agent-0.10.3-py3-none-any.whl`, `bitwig_agent-0.10.3.tar.gz`, `SHA256SUMS`.
- `SHA256SUMS` of v0.10.3 (from `gh release download v0.10.3 -R BANANASJIM/bitwig-agent -p SHA256SUMS`):
  - `a49e1e0a9c3d7c82c4e1322637ba59ff7d2e8ca582a05e97e5a84eb1acf1e185  BitwigAgent.bwextension`
  - `52e0065132a48bd94cfe5ee5ba4131ed835f4749c6dc2e82a25377a4f131f8cc  bitwig_agent-0.10.3.tar.gz`
  - `ff8912803f51474650ecc8645beaf0e07de2d0b683386c88fcea9a3891e717b1  bitwig_agent-0.10.3-py3-none-any.whl`
- The owner's extension from Windows reports `Version=0.10.3`, `build=a05b69ff+0412673214bf`
  (`bitwig-agent-build.properties` inside the archive), so 0.10.3 matches what was in use.
- `pyproject.toml` at v0.10.3: build backend `hatchling>=1.27,<2`; `requires-python >=3.11`; dependencies
  `mcp>=2.3.0,<3`, `mido>=1.3,<2`, `pydantic>=2.12,<3`, `wcwidth>=0.3,<1`; extras `audio = numpy, scipy, soundfile`,
  `analysis = music21`; scripts `bitwig-agent`, `bitwig-agent-mcp`, `bitwig-agent-install`.
- nixpkgs of this flake (nixos-unstable through nix-base), measured with `nix eval`: `python3Packages.mcp` 2.3.0,
  `mido` 1.3.3, `pydantic` 2.13.4, `wcwidth` 0.9.2, `numpy` 2.5.4, `scipy` 1.18.1, `soundfile` 0.14.0,
  `hatchling` 1.33.0; `music21` missing.
- The extension reads the TCP port from the environment variable `BITWIG_AGENT_PORT` (strings in the class files);
  the default port is in upstream `PROTOCOL.md` / `USAGE.md`, read it there.
- This repository packages `muscriptor` with `pkgs/muscriptor/{default.nix,version.json}`, `scripts/updater` and
  `scripts/list`; follow that layout.

## 3. Research

Read before writing code, at tag `v0.10.3`: `README.md`, `INSTALL.md` (sections "Persistent pipx installation",
"Linux", "Custom location and existing installations", offline install), `PROTOCOL.md`, `USAGE.md`, `pyproject.toml`,
`packaging/` (the AUR `PKGBUILD` shows how a distribution packages both halves; mirror it), and
`src/bitwig_agent/install.py` (how the installer locates and verifies the extension; the `--extension` flag).

Decisions:

- Python part from the GitHub source tag with `buildPythonApplication`, `pyproject = true`, `build-system =
  [ hatchling ]`, dependencies plus the `audio` extra (`numpy scipy soundfile`). Run the upstream unit tests that need
  no Bitwig (`pytestCheckHook`, disable what needs a live host and say why in a comment).
- Extension: `fetchurl` of the release asset with the hash from `SHA256SUMS` (convert to SRI with
  `nix hash convert`), installed to `$out/share/bitwig-agent/BitwigAgent.bwextension`. This is the same file the
  upstream installer downloads and the AUR package ships.
- Rejected: building the extension from `extension/` with Maven or Gradle. It needs the Bitwig extension API jars and
  per-version insertion classes (`BitwigAgentGridInsertion_6_1_{4,7,10}`); upstream ships one verified artifact per
  release and its own installer refuses a mismatched version. A source build is a separate plan if ever wanted.
- Rejected: the wheel from PyPI. The source tag is reviewable and tested in the build.
- Rejected: `pipx` at runtime. Not reproducible, and against the rule that packages come from Nix.
- Version source of truth: one `version.json` with the source hash and the extension hash; the updater refreshes
  both for the same tag. Upstream releases are pre-releases; the updater must accept them (unlike a
  "latest stable" query).

## 4. Design

- `pkgs/bitwig-agent/version.json`: `version`, `source {type, owner, repo, tagPrefix, hash}`, `extensionHash`.
- `pkgs/bitwig-agent/default.nix`: `python3Packages.buildPythonApplication`; `postInstall` copies the fetched extension
  into `share/bitwig-agent/`; `meta` with `description`, `homepage`, `license = lib.licenses.mit`, `mainProgram =
  "bitwig-agent"`, `platforms = lib.platforms.linux`.
- Register in `default.nix` and `overlays/default.nix` next to `muscriptor`.
- `scripts/updater`: add the package; it must update the source hash and `extensionHash` together.
- A check in the flake (same mechanism as `muscriptor-serve`): runs `bitwig-agent --help`,
  `bitwig-agent-mcp --help` (or the documented offline discovery command), and compares
  `sha256sum $out/share/bitwig-agent/BitwigAgent.bwextension` with the pinned value; also unzips it and asserts
  `bitwig-agent-build.properties` says `Version=<version>`.
- No service, no network at build time beyond fixed-output fetches.

## 5. Files to touch

- `pkgs/bitwig-agent/default.nix` (new)
- `pkgs/bitwig-agent/version.json` (new)
- `pkgs/bitwig-agent/check.nix` (new, the check above)
- `default.nix`, `overlays/default.nix`, `flake.nix` (check wiring), `ci.nix` if packages are listed there
- `scripts/updater`, `scripts/list` if they list packages by name
- `README.md` (package list)
- `changelog.d/` fragment via `changelog-add`
- This plan: progress log, then move to `docs/exec-plans/completed/`

## 6. Steps

1. Read the upstream files listed in Research at tag v0.10.3. Outcome: the default port and the offline commands are
   noted in the progress log with the file they came from.
2. Write `version.json` and `default.nix`; `nix build .#bitwig-agent -L`. Outcome: build succeeds, tests run.
3. Add the check; `nix flake check -L`. Outcome: green.
4. Updater: run it in dry mode for bitwig-agent. Outcome: it reports 0.10.3 as current.
5. NUR restricted evaluation as for muscriptor (see `docs/` or the progress log of
   `docs/exec-plans/completed/2026-12-31-skeleton-and-muscriptor.md`). Outcome: evaluates.
6. Changelog fragment, README, commit, push the branch. Outcome: `git status` clean, branch pushed
   (`git log origin/feat/bitwig-agent -1` equals `HEAD`).

## 7. Verification

- `nix build .#bitwig-agent && ./result/bin/bitwig-agent --help && ./result/bin/bitwig-agent-mcp --help` exit 0
  (if `--help` starts a server for the MCP entry point, use the documented discovery flag instead and say so).
- `sha256sum result/share/bitwig-agent/BitwigAgent.bwextension` prints
  `a49e1e0a9c3d7c82c4e1322637ba59ff7d2e8ca582a05e97e5a84eb1acf1e185`.
- `unzip -p result/share/bitwig-agent/BitwigAgent.bwextension bitwig-agent-build.properties` contains
  `Version=0.10.3`.
- `nix flake check -L` green; `nix fmt` leaves no diff; the restricted NUR evaluation passes.
- The pushed branch contains every commit (`git status -sb` shows no "ahead").

## 8. Risks and rollback

- Upstream tests may need a running Bitwig: disable only those, each with a reason. Detected by the build log.
- `mcp` 2.3.0 is the lower bound of the upstream range; if the build's dependency check fails on a version bound,
  report it, do not relax bounds silently (`pythonRelaxDeps` only with a reason in a comment).
- Rollback: revert the merge; nothing consumes the package until the plan for the owner's system configuration merges.

## 9. Progress log

- 2026-12-31: plan written by the orchestrator; upstream release, hashes and nixpkgs versions measured.
- 2026-12-31, step 1 (research), measured in this worktree:
  - Upstream tag `v0.10.3` is an annotated tag; it peels to commit `817068f597affbf92f44ed20c59f1b849db4f303`.
    Read at that commit: `pyproject.toml` (hatchling `>=1.27,<2`, `requires-python >=3.11`, `audio` and `analysis`
    extras, scripts `bitwig-agent`, `bitwig-agent-mcp`, `bitwig-agent-install`, `[tool.pytest.ini_options]` with
    `addopts = -m 'not local_resource'`), `packaging/aur/PKGBUILD` (builds the wheel from the sdist, installs the
    extension to `/usr/share/bitwig-agent/`, checkdepends pytest, hypothesis, numpy, scipy, soundfile, librsvg;
    ignores `test_aur_workflow.py` and `test_release.py`), `src/bitwig_agent/install.py` (`--extension`,
    `--destination`, `--mcp-config`; `--mcp-config` and `--help` run offline), `src/bitwig_agent/frontends/mcp.py`
    (`main` parses arguments before the server starts, so `--help` exits 0 offline), `PROTOCOL.md` line 18 and
    `INSTALL.md` line 220 (default endpoint `127.0.0.1:61172`, `BITWIG_AGENT_PORT`), `INSTALL.md` lines 23-29
    (`pipx run --spec ... --help` as the offline discovery command), `THIRD_PARTY_NOTICE.md` (Gson 2.10 under
    Apache-2.0, bundled in the extension), `LICENSE` (MIT).
  - Upstream has no Dockerfile or Compose file (`find` over the tag), so no `docs/vendor-blueprints/` entry is needed.
  - `SHA256SUMS` of v0.10.3 downloaded with `gh release download` and checked with `sha256sum -c`: the extension and
    the sdist are OK. The AUR `sha256sums` match the same digests.
  - Hashes for `version.json`: source archive `nix store prefetch-file --unpack` = `sha256-oV+iSUsKHgRDDbeWTeMekxHqlOUWm+n3zpmAJeRSBIw=`;
    extension `nix store prefetch-file` = `sha256-pJ4eCpw9fILE4TImN7pZ/30ujKWCoF6X5ahOsazx4YU=` (equals hex
    `a49e1e0a...` of SHA256SUMS).
  - Design decisions taken while reading:
    - `version.json` holds the extension as `extension: {asset, hash}` instead of the flat `extensionHash` of the
      design above, because the updater needs the asset name to build the download URL. `source.includePrereleases:
      true` makes the updater use the release list (`/releases/latest` skips pre-releases).
    - Licence `[ mit asl20 ]`: the Python package is MIT, the bundled Gson is Apache-2.0.
    - The Python dependencies include the `audio` extra (numpy, scipy, soundfile), as the design above says.
    - Tests: `pytestCheckHook` with `disabledTestPaths` for `test_aur_workflow.py` and `test_release.py` (they
      read repository tooling and the release process), as the AUR recipe does.
  - Missing from the repository: no `changelog.d/` directory and no `changelog-add` on this machine. The skeleton
    plan recorded "no changelog fragment"; this plan follows that.
  - nixpkgs: `python3Packages` (default Python, 3.14.11 in the build), `librsvg` for the test of `rsvg-convert`.
- 2026-12-31, step 2 (package): `pkgs/bitwig-agent/{default.nix,version.json}`, registered in `default.nix` and
  `overlays/default.nix` next to muscriptor. Three build runs of `nix build .#bitwig-agent`:
  - Run 1 failed: 37 failed and 8 errors in the upstream tests. Causes: `git` missing in the sandbox (39 tests in
    `test_changes.py` and `test_native_harness.py`); the tests start `bitwig-agent` by name, but the hook runs after
    the install without `$out/bin` on PATH (3 tests and the 3 SIGTERM assertions of one harness test); the coverage
    gate test runs `diff-cover` (8 errors). Fixed with `git` in `nativeCheckInputs`, `preCheck` that puts
    `$out/bin` first on PATH, and `diff-cover` in `nativeCheckInputs`.
  - Run 2 failed only in `test_coverage_gate.py` (4 tests): `diff-cover` was not on PATH.
  - Run 3: `4904 passed, 34 skipped, 8 deselected`, exit 0. Build time about 2.5 minutes of tests.
  - Deviation: nixpkgs has `diff-cover` 10.6.0, upstream pins 11.0.4 in `pyproject.toml` (`pixi` dev feature). The
    gate test passes with 10.6.0 (it checks the `80%` and `90%` strings). Kept nixpkgs, as the rule says; the test
    is a dev tool only, not a runtime dependency.
  - Not broken down: the 34 skipped tests (optional pieces such as the `music21` and `pyloudnorm` reference tests use
    `importorskip`); the 8 deselected are the `local_resource` tests (`pyproject.toml` `addopts`).
  - Deviation, extension: `version.json` holds `extension: {asset, hash}` instead of the flat `extensionHash` of the
    design, because the updater needs the asset name for the download URL.
  - Deviation, properties: the plan says `unzip -p ... bitwig-agent-build.properties` contains `Version=0.10.3`. The
    real key is lower case: the file holds `version=0.10.3` and `build=a05b69ff+0412673214bf`, as
    `scripts/build.py` writes it. The build `a05b69ff+0412673214bf` is the one the owner's Windows extension reports.
- 2026-12-31, step 2 (verification of the outputs), `result` of the final build:
  - `bitwig-agent --help`, `bitwig-agent-mcp --help` exit 0 (offline). `bitwig-agent --version` prints
    `bitwig-agent 0.10.3`; `bitwig-agent-install --version` prints `bitwig-agent-install 0.10.3`.
  - `sha256sum result/share/bitwig-agent/BitwigAgent.bwextension` = `a49e1e0a9c3d7c82c4e1322637ba59ff7d2e8ca582a05e97e5a84eb1acf1e185`.
  - `bitwig-agent-install --mcp-config` contains `"BITWIG_AGENT_PORT": "61172"`.
  - `bitwig-agent status` without a running Bitwig prints `{"code":"unavailable","reason":"transport", ...
    Connect call failed ('127.0.0.1', 61172)}`, the expected result.
- 2026-12-31, step 3 (`passthru.tests.smoke`, `pkgs/bitwig-agent/check.nix`): runs both commands with `--help`,
  `bitwig-agent-install --version` and `--mcp-config` (port check), installs the extension with `--extension` into a
  scratch `--destination` and compares it byte for byte with the package file, checks the hash against
  `extension.hash` through `builtins.convertHash`, and reads `version=` from the archive. Flake check name
  `bitwig-agent-smoke`. Result: exit 0.
  - `nix flake check --print-build-logs`: exit 0. Checks present for the current system: `bitwig-agent-smoke`,
    `muscriptor-serve`, `scripts-unit-tests` (the updater and list unit tests). The check omits `aarch64-linux`
    because this machine is x86_64: the aarch64 build is not verified.
- 2026-12-31, step 4 (updater, Python, extended): `scripts/updater/index.py` now
  - reads pre-releases when `source.includePrereleases` is true (`/releases?per_page=30`, first non-draft entry;
    `/releases/latest` skips pre-releases, which upstream v0.10.3 is);
  - refreshes `extension.hash` from the release asset, and checks it against the release's `SHA256SUMS` entry;
  - refreshes `pnpmDepsHash` only for packages that have that key (it was written for every package before).
  Muscriptor is unchanged in behaviour. Tests: `scripts/updater/test_index.py` (15 tests, OK). Live run:
  `python3 scripts/updater/index.py --check bitwig-agent muscriptor` prints `bitwig-agent: 0.10.3 is current`,
  `muscriptor: 0.4.0 is current`, exit 0; `extension_hash` for v0.10.3 returns the SRI above, matching `SHA256SUMS`.
- 2026-12-31, step 5 (NUR evaluation): the command of `build.yml` with `-I "$PWD"`: exit 0. `nix-build ci.nix`: exit 0.
- 2026-12-31, step 6 (README, list script): `scripts/list/index.py` evaluates `meta.license` as a list now, because
  the package has two licences (MIT and Apache-2.0 for the bundled Gson); the old expression failed on a list. A list
  is shown with " AND ". `README.md` row generated: `bitwig-agent | custom | 0.10.3 | ... | MIT AND Apache-2.0`.
  - No changelog fragment: the repository has no `changelog.d/` and `changelog-add` is not installed here, as in the
    skeleton plan.
- 2026-12-31, not caused by this plan, found while formatting: `nix fmt` fails in the current tree. The flake sets
  `formatter = nixfmt` (bare, `flake.nix` is not changed by this plan); nixfmt 1.5.0 then reads stdin without files
  and fails with "unexpected end of input". Not verified at the base commit. Formatting was checked per file with
  `nixfmt --check` (nixfmt 1.5.0 from nixpkgs): all Nix files of this change pass; `pkgs/bitwig-agent/default.nix`
  was formatted with it once.
- Reviewer: no `reviewer` agent type exists in this session, so no review ran.
- 2026-12-31, step 7 (commit and push): commits `0293a22` (package, updater, list script, README), `e043cf3` (plan
  moved to `completed/`, status `review`), pushed to `origin/feat/bitwig-agent` (no pull request, as ordered).
  - The push published the orchestrator's plan commits `b5c94e4` and `68900c5`, which quote the owner's path on
    their workstation in the goal. `440c336` replaces that path with a placeholder. The history was not rewritten;
    the squash merge keeps the path out of `main`.

## 10. Open questions

- Package music21 for the `analysis` extra? Owner, later; not needed for this plan.
