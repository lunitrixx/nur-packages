# Move audiogridder from the old package repository into this repository

Agent profile: claude-haiku
Status: done

## 1. Goal and non-goals

Owner, 2026-12-31: "Dann kannst du anfangen das Musik-Zeug aus dem alten Paket-Repository in meine NUR-Packages-Repo zu
übernehmen, aber nach dem neuen Muster bitte. Immer mit der version.json. Sollte klar sein." Then: "Das sind 4 Agenten und
4 PRs [...] Außerdem kannst du gleich schauen, ob es neuere Versionen gibt bei der Gelegenheit." And on the repository:
"die Scripts [...] nur den Aufbau, aber mit eigenem, besserem Code" (spelling corrected).

Goal: `audiogridder` exists here in this repository's pattern (`pkgs/audiogridder/default.nix` plus `pkgs/audiogridder/version.json`,
registered in `default.nix` and `overlays/default.nix`, tests through `passthru.tests`, kept current by
`scripts/updater`), under the same attribute name, at the newest upstream version. One package, one branch
(`feat/audiogridder`), one pull request. The other three music packages are separate branches with their own agents.

Acceptance criteria: the package builds here; its output has the same file list and identical plugin or program
binaries as the old package repository build of the same version; its tests are carried over and green; `version.json` is read by
the package and read and written by the updater; the updater reports it current.

Non-goals: the other music packages; removing it from the old package repository; switching the owner's system configuration to this
overlay (follow-up plans).

## 2. Current state (2026-12-31, measured by the orchestrator)

- Source: `pkgs/by-name/au/audiogridder/` of the old package repository at `952b6c9`;
  version there: 1.3.6.
- Newest upstream: 1.3.6 (git tags, measured 2026-12-31: v1.3.6 is the newest).
- Tests to carry over: the smoke check (entry `audiogridder`) and the end-to-end test `modules/flake/checks/audiogridder-e2e-test.nix` with its JUCE host directory.

Facts shared by all four packages:
 (2026-12-31, measured by the orchestrator)

- Source repository: the old package repository at `952b6c9` (2026-12-31), checked out locally (path not recorded). Packages under `pkgs/by-name/<xx>/<name>/package.nix`:
  - `au/audiogridder/` with `package.nix`, `cpuinfo-linux-sleep.patch`, `prepare-before-plugins.patch`;
  - `bi/bitwig-studio6/package.nix` (vendored from nixpkgs 6.0.6, bumped to 6.1.10);
  - `se/serum2/package.nix` (`requireFile`, name `Serum2_Linux_Beta_26-10-31_bbcd310_x86_64.tar.xz`, sha256
    `55c6c38a...827a`, autoPatchelf);
  - `to/toneboosters-archive/package.nix` (`fetchurl` with `curlOptsList = [ "--user-agent" "Mozilla/5.0 (X11; Linux x86_64)" ]`).
- Their update sources are declared in that repository's `pkgs/upstreams.toml`: `audiogridder` git tags of
  `https://github.com/MistaMin/audiogridder` (`v(\d+\.\d+\.\d+)`); `bitwig-studio6` page regex on
  `https://www.bitwig.com/download/` (`dl/Bitwig%20Studio/(\d+\.\d+\.\d+)/installer_linux`, stable installer links only);
  `toneboosters-archive` page regex on `https://www.toneboosters.com/changelog.html` (`TB_Archive_v(\d+\.\d+\.\d+)`).
  Serum 2 has no automatic source.
- Their tests in that repository: `modules/flake/checks/smoke-tests.nix` (entries for `toneboosters-archive` and
  `audiogridder`; bitwig-studio6 is listed as having no headless entry point) and
  `modules/flake/checks/audiogridder-e2e-test.nix` (a real server and plugin client under Xvfb with a small JUCE host).
  Packaging notes: its `docs/PACKAGING.md` and the completed plans `2026-11-24-audiogridder.md`,
  `2026-12-03-bitwig-studio-6-1-10.md`.
- This repository: `pkgs/muscriptor` and `pkgs/bitwig-agent` show the pattern; `version.json` today knows the source
  type `github-release` (`owner`, `repo`, `tagPrefix`, `hash`); `bitwig-agent` adds an `extension` asset. The updater is
  `scripts/updater/index.py` with tests in `scripts/updater/test_index.py`.
- Consumers: the owner's system configuration uses `pkgs.audiogridder`, `pkgs.serum2`, `pkgs.toneboosters-archive` and
  `pkgs.bitwig-studio6` through the old package repository overlay (`modules/home/audio-plugins`, `modules/home/bitwig`).


## 3. Research

Read the package, its patches, tests and its `upstreams.toml` entry in the old package repository, and `pkgs/muscriptor` and
`pkgs/bitwig-agent` here for the pattern. Copy the build logic and every comment that records a decision; write the
version and source handling anew around `version.json`. The scripts of this repository are its own code: extend them
in their style with tests, never paste code from elsewhere.

Unfree: if the package is unfree, find out how this flake's `nix flake check` and the NUR evaluation treat unfree
packages and choose the narrowest working option (a predicate limited to the package names). Record the decision.
CI: `ci.nix` builds every package; exclude the package only if CI cannot build it (requireFile, size), with the reason
in a comment.

## 4. Design

Updater: Use `github-release` if every tag has a release with the source tarball asset (check); otherwise add the source type `github-tag` (regex over tags) with tests.

## Code quality

Owner, 2026-12-31: "Ich will ja nur die Struktur, aber besseren Code, also auch besseren Nix-Code." Rules for every package here (read the nixpkgs manual of the locked nixpkgs for each point, cite the section in your progress log):
- `stdenv.mkDerivation (finalAttrs: { ... })` / `buildPythonApplication` with `finalAttrs` or `rec`-free attributes; never `rec`.
- No `with pkgs;` or `with lib;` at file level; `with python3Packages; [ ... ]` only inside a list.
- Version, source and hashes only from `version.json` via `lib.importJSON ./version.json`; nothing duplicated in Nix.
- `strictDeps = true` where the builder supports it; `nativeBuildInputs` vs `buildInputs` correct.
- `meta`: description, homepage, changelog (if upstream has one), license, `sourceProvenance` for binaries
  (`lib.sourceTypes.binaryNativeCode`), platforms, `mainProgram` where there is a program; `maintainers` empty.
- Tests in `passthru.tests`; `lib.getExe`/`lib.getExe'` instead of hand-written `${pkg}/bin/x` paths.
- No `builtins.fetch*` or IFD; fixed-output fetchers only; no network in builds.
- Comments explain decisions only.

These rules land as `docs/PACKAGING.md` through `feat/editorconfig-formatter`.

## 5. Files to touch

- `pkgs/audiogridder/` (new: `default.nix`, `version.json`, patches and test files as needed)
- `default.nix`, `overlays/default.nix`, `ci.nix` and `flake.nix` only where needed
- `scripts/updater/index.py`, `scripts/updater/test_index.py`, `scripts/list/index.py` where the design says so
- `README.md` (package table)
- This plan (progress log, then `docs/exec-plans/completed/`)

## 6. Steps

1. Research; findings with file references in the progress log.
2. Updater change with tests: `python3 -m unittest discover -s scripts/updater` green.
3. Package and tests: `nix build .#audiogridder -L`; compare with the old package repository build (`diff` of the file lists, `cmp` of the
   binaries); `nix build .#checks.x86_64-linux.<test>` green.
4. `nix fmt` (if the formatter branch has landed on main, after merging origin/main), `nix flake check -L` and the NUR
   evaluation command of `.github/workflows/build.yml`, all green.
5. Merge origin/main (other music branches and the formatter branch land in between; resolve conflicts in `default.nix`,
   `overlays/default.nix`, `README.md`, `scripts/` by keeping both sides), commit, push. No pull request. Do not run
   `act` and no VM tests: the orchestrator does.

## 7. Verification

- `nix build .#audiogridder` and its tests green; comparison with the old package repository recorded.
- `nix flake check -L` and the NUR evaluation green.
- Updater dry run reports `audiogridder` current (or manual for serum2).

## 8. Risks and rollback

Revert the merge; nothing consumes the package from here until the plan for the owner's system configuration.

## 9. Progress log

- 2026-12-31: plan written by the orchestrator. Merge position 2 of 4 (toneboosters-archive, audiogridder,
  bitwig-studio6, serum2), after PR #5, `fix/bitwig-agent-root-builder` and `feat/editorconfig-formatter`.
- 2026-12-31, step 1, research (measured by the agent):
  - Source read: the previous package's `package.nix` (952b6c9), `cpuinfo-linux-sleep.patch`,
    `prepare-before-plugins.patch`; tests `modules/flake/checks/smoke-tests.nix` (entry `audiogridder`) and
    `modules/flake/checks/audiogridder-e2e-test.nix` with `_audiogridder-e2e/host`.
  - Upstream releases (`api.github.com/repos/MistaMin/audiogridder/releases`): v1.3.6 is the newest, not a pre-release.
    v1.3.0 to v1.3.6 each ship `AudioGridder-<v>-source.tar.gz` and `SHA256SUMS.txt`; `/releases/latest` returns v1.3.6.
    The v1.3.6 source asset has SHA-256 `eabf3a7c...53bb`, SRI `sha256-6r86fC97...TU7s=`, the same hash as the
    previous package. The checksum manifest is named `SHA256SUMS.txt` (not `SHA256SUMS` as in Bitwig's release).
  - Tag archive `archive/refs/tags/v1.3.6.tar.gz`: 272 entries, one of them under `JUCE/` (an empty submodule
    directory). The release source asset: 5828 entries under `JUCE/`. So `fetchFromGitHub` is rejected: the tag
    archive does not build the plugin. Source type `github-tag` is rejected for the same reason: a tag has no source
    asset, and the tag archive is the wrong content. The updater's `github-release` gains an `asset` template instead.
  - nixpkgs (NIX_PATH nixpkgs, `pkgs/by-name/au/`): no `audiogridder`, so the package is `custom`. `lsp-plugins` is
    in nixpkgs (1.2.37) for the end-to-end test.
  - Licence: MIT and AGPL-3.0-only (JUCE option). Both are free, so no unfree predicate is needed; `nix flake check` and
    the NUR evaluation see no unfree package.
  - Build description: the `CMakeLists.txt` of the release source tarball (cited in `default.nix`). The vendor publishes
    no Dockerfile or Compose file, so no `docs/vendor-blueprints/` entry.
  - Rules read in `docs/PACKAGING.md` of `feat/editorconfig-formatter` (not yet on main) and applied: `finalAttrs`,
    no `rec`, `strictDeps`, `lib.importJSON`, `lib.getExe`, `maintainers = [ ]`, no `sourceProvenance` (built from
    source, no shipped binary). Nixpkgs manual sections cited there: `stdenv/attributes.md` (fixed-point arguments),
    `stdenv/meta.chapter.md` (`mainProgram`, `platforms`), `stdenv/passthru.chapter.md` (`passthru.tests`).
  - Changelog fragments: the repository keeps none (`git ls-tree origin/main`), so none is written.
- 2026-12-31, step 2, updater: `scripts/updater/index.py` gains the optional `asset` (template with `{version}`) and
  `checksums` (default `SHA256SUMS`) fields of a `github-release` source. With `asset` the source hash is the verified
  release asset, not the tag archive. `extension_hash` is renamed `release_asset_hash`, now with the manifest name as a
  parameter; the Bitwig extension keeps its behaviour. Tests in `scripts/updater/test_index.py`: 19 tests, green.
  Real check: `release_asset_hash` for v1.3.6 returns the hash in `version.json`; `scripts/updater/index.py --check`
  reports `audiogridder: 1.3.6 is current`.
- 2026-12-31, step 3, package: `pkgs/audiogridder/` (`default.nix`, `version.json`, both patches unchanged, `check.nix`
  for the smoke test ported from `smoke-tests.nix`, `e2e-check.nix` and `e2e-host/` ported from the end-to-end test,
  whose `_base.nix` import is replaced by the `audiogridder` argument). Registered in `default.nix` and
  `overlays/default.nix`; README table regenerated with `scripts/list/index.py`.
  Built here: `nix build .#audiogridder` (nixpkgs rev `0a961f2`, the locked one), 439 compile steps, exit 0.
  The package is `custom` (see step 1), `version.json` is read by `default.nix` (`importJSON`, version, source
  URL from `owner`/`repo`/`tagPrefix`/`asset`, `hash`), and the updater writes the same fields.
- 2026-12-31, step 3, comparison with the previous package (same nixpkgs, `callPackage` of the previous package's `package.nix`):
  - File list: 46 entries, identical in both outputs.
  - `bin/AudioGridderServer` and `libexec/audiogridder/AudioGridderPluginTray`: byte-identical.
  - The 9 plugin files (3 VST3, 3 CLAP, 3 LV2) differ in 31 bytes, all of them the embedded output store path
    (`/nix/store/<hash>-audiogridder-1.3.6/libexec/...`, from the tray-app patch). With the output hash replaced by the
    other one, all 9 are byte-identical. The output hash differs: this recipe sets `strictDeps = true`, the
    previous recipe does not, and that is the only deliberate change to the build recipe. Inputs, patches, flags
    and build commands are the same in both.
- 2026-12-31, step 3, tests:
  - `nix build .#checks.x86_64-linux.audiogridder-smoke`: green. Log: 1031 resolved shared-library lines, none
    "not found".
  - `nix build .#checks.x86_64-linux.audiogridder-e2e.driver`: green (exit 0). The host (`e2e-host`) compiles, the
    NixOS test script passes the linter. The VM itself was not run: the plan leaves VM tests to the orchestrator.
  - Smoke run of the built server, `AudioGridderServer -server` with a scratch `HOME` for 15 s: it keeps running
    (killed by `timeout`, not crashed), logs `server started: ID=0, PORT=55056` and scans the installed VST3 plugins.
- 2026-12-31, step 4, checks:
  - `python3 -m unittest discover -s scripts/updater -p 'test_*.py'`: 19 tests, OK. `scripts/list`: 2 tests, OK.
  - `nix build .#checks.x86_64-linux.scripts-unit-tests`: exit 0.
  - `nix flake check --no-build`: all outputs evaluate ("all checks passed"); aarch64 omitted by nix (not built here).
    A full `nix flake check -L` would also run the audiogridder VM test, which step 5 leaves to the orchestrator.
  - NUR evaluation command of `.github/workflows/build.yml`: exit 0; the XML lists `audiogridder` 1.3.6.
  - `nixfmt --check` (the flake's formatter, 1.5.0) on the changed `.nix` files: clean. `nix fmt` was not run over
    the repository: the formatter branch (`feat/editorconfig-formatter`) is not on main yet.
  - Updater: `python3 scripts/updater/index.py --check` reports `audiogridder: 1.3.6 is current`.
  - Real network check of the updater's new path: `release_asset_hash` for v1.3.6 returns the hash in `version.json`.
- 2026-12-31, step 5: `origin/main` (fetched, `8bb8ca9`) is already contained in this branch: nothing to merge.
  `feat/editorconfig-formatter`, `fix/bitwig-agent-root-builder` and PR #5 are not on main, so their rules are applied
  from the branch's `docs/PACKAGING.md` and no formatter run covers the repository. Three commits on this branch
  (updater, package, plan); no pull request.
- Deviations from the plan, for the orchestrator: (a) the e2e test is kept in `passthru.tests` as `e2e`, but
  `nix build` of the full VM test is not run here; (b) the e2e host takes `audiogridder.buildInputs` instead of a
  duplicated list; (c) a comment that pointed to a log outside this repository was dropped from the tray-path comment.

## 10. Open questions

None for the agent.
- 2026-12-31, step 5 again, after `origin/main` moved to `df84dba` (#8 formatter, packaging rules, pre-commit hook,
  readme-current and formatting checks; #5, #7 merged before it): merged into the branch. One conflict, in
  `scripts/updater/test_index.py`: main had only reformatted the `with` statement (parenthesised form, ruff); the
  resolution keeps that form with this branch's `release_asset_hash` names. `nix fmt` (ruff on the updater tests) then
  changed that file; the package files were already clean. `python3 scripts/list/index.py` regenerated the README
  table without a change; `index.py --check` passes. The package follows `docs/PACKAGING.md`: no change was needed.
