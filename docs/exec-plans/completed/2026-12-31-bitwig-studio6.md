# Move bitwig-studio6 from the old package repository into this repository

Agent profile: claude-haiku
Status: done

## 1. Goal and non-goals

Owner, 2026-12-31: "Dann kannst du anfangen das Musik-Zeug aus dem alten Paket-Repository in meine NUR-Packages-Repo zu
übernehmen, aber nach dem neuen Muster bitte. Immer mit der version.json. Sollte klar sein." Then: "Das sind 4 Agenten und
4 PRs [...] Außerdem kannst du gleich schauen, ob es neuere Versionen gibt bei der Gelegenheit." And on the repository:
"die Scripts [...] nur den Aufbau, aber mit eigenem, besserem Code" (spelling corrected).

Goal: `bitwig-studio6` exists here in this repository's pattern (`pkgs/bitwig-studio6/default.nix` plus `pkgs/bitwig-studio6/version.json`,
registered in `default.nix` and `overlays/default.nix`, tests through `passthru.tests`, kept current by
`scripts/updater`), under the same attribute name, at the newest upstream version. One package, one branch
(`feat/bitwig-studio6`), one pull request. The other three music packages are separate branches with their own agents.

Acceptance criteria: the package builds here; its output has the same file list and identical plugin or program
binaries as the old package repository build of the same version; its tests are carried over and green; `version.json` is read by
the package and read and written by the updater; the updater reports it current.

Non-goals: the other music packages; removing it from the old package repository; switching the owner's system configuration to this
overlay (follow-up plans).

## 2. Current state (2026-12-31, measured by the orchestrator)

- Source: `pkgs/by-name/bi/bitwig-studio6/` of the old package repository at `952b6c9`;
  version there: 6.1.10.
- Newest upstream: 6.1.10 (download page, stable installer links, measured 2026-12-31: no newer stable).
- Tests to carry over: none exist (GUI, no headless entry point); add a check that the installed `bitwig-studio` launcher and the bundled JRE resolve all libraries (ldd, no "not found").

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

Updater: Use the source type `page-regex` from `feat/toneboosters-archive`. Build the package first; when that branch is merged to main, merge origin/main and use the type. Do not write a second implementation; if it is not merged when you are otherwise done, report and wait.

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

- `pkgs/bitwig-studio6/` (new: `default.nix`, `version.json`, patches and test files as needed)
- `default.nix`, `overlays/default.nix`, `ci.nix` and `flake.nix` only where needed
- `scripts/updater/index.py`, `scripts/updater/test_index.py`, `scripts/list/index.py` where the design says so
- `README.md` (package table)
- This plan (progress log, then `docs/exec-plans/completed/`)

## 6. Steps

1. Research; findings with file references in the progress log.
2. Updater change with tests: `python3 -m unittest discover -s scripts/updater` green.
3. Package and tests: `nix build .#bitwig-studio6 -L`; compare with the old package repository build (`diff` of the file lists, `cmp` of the
   binaries); `nix build .#checks.x86_64-linux.<test>` green.
4. `nix fmt`, `nix flake check --no-build`, the checks of this package and of the scripts by name
   (`nix build .#checks.x86_64-linux.<name>`), and the NUR evaluation command of `.github/workflows/build.yml`, all
   green. Never run the full `nix flake check` or build `muscriptor` on this machine: it computes the torchaudio and
   torchcodec test suites for most of an hour. The full check runs on GitHub in the pull request.
5. Merge origin/main (other music branches and the formatter branch land in between; resolve conflicts in `default.nix`,
   `overlays/default.nix`, `README.md`, `scripts/` by keeping both sides), commit, push. No pull request. Do not run
   `act` and no VM tests: the orchestrator does.

## 7. Verification

- `nix build .#bitwig-studio6` and its tests green; comparison with the old package repository recorded.
- `nix flake check --no-build`, the named checks and the NUR evaluation green; the full check is green in the pull
  request.
- Updater dry run reports `bitwig-studio6` current (or manual for serum2).

## 8. Risks and rollback

Revert the merge; nothing consumes the package from here until the plan for the owner's system configuration.

## 9. Progress log

- 2026-12-31: plan written by the orchestrator. Merge position 3 of 4 (toneboosters-archive, audiogridder,
  bitwig-studio6, serum2), after PR #5, `fix/bitwig-agent-root-builder` and `feat/editorconfig-formatter`.
- 2027-01-01: orchestrator: merged main; the full flake check is left to GitHub (owner's order to save power).
- 2027-01-01, agent: research (step 1).
  - Upstream: `https://www.bitwig.com/download/` lists one stable installer, `dl/Bitwig%20Studio/6.1.10/installer_linux`.
    The locked nixpkgs (`0a961f2`) has `bitwig-studio6` 6.1.10 too. Newest stable is 6.1.10.
  - Hash: `nix store prefetch-file` of the 6.1.10 installer gives `sha256-nw9YWDZ4...EOg=`, the hash the replaced build uses.
  - Build logic: taken from the replaced build (the package of old package repository, `bi/bitwig-studio6/package.nix`, 952b6c9).
    Compared with nixpkgs' `pkgs/by-name/bi/bitwig-studio6/package.nix` at the locked rev. nixpkgs adds, on top of that build,
    a `LD_LIBRARY_PATH` prefix for alsa-lib, fontconfig and freetype to the launcher and an `updateScript`. Not taken: the
    output must equal the replaced build (see open question 2).
  - Unfree: the flake had no unfree policy on `main`. Chosen: `nixpkgs-config.nix` with `allowUnfreePredicate` listing only
    `bitwig-studio6` by `pname`, wired into `default.nix`, `flake.nix` (`pkgsFor`); `ci.nix` takes `default.nix`'s pkgs.
    Same shape as `feat/toneboosters-archive`; the two branches add the same file, the merge keeps both names in the list.
    Rejected: a global `allowUnfree = true`, which would widen the policy to every package.
  - Packaging rules (`docs/PACKAGING.md`, nixpkgs manual `stdenv/attributes.md`, `stdenv/meta.chapter.md`,
    `build-helpers/fetchers.chapter.md`): `finalAttrs`, no `rec`, `lib.importJSON ./version.json`, `strictDeps`, `lib.getExe`,
    `passthru.tests`, `maintainers = [ ]`, `sourceProvenance` `binaryNativeCode`.
  - Changelog fragments: the repository keeps none (`ls` of the root and `docs/`), so none is added.
- 2027-01-01, agent: package and test (step 3).
  - `pkgs/bitwig-studio6/{default,check}.nix`, `version.json` (`page-regex`, the type of `feat/toneboosters-archive`).
    `nix build .#bitwig-studio6` builds; auto-patchelf: 0 unsatisfied dependencies.
  - Comparison with the replaced build (same locked nixpkgs, `callPackage` of its `package.nix`): file list identical
    (4531 entries, including symlinks); 4043 regular files, 0 differences after replacing the output's own store hash in the
    file contents; runtime references identical except the package's own output path; launcher text identical.
  - Check `bitwig-studio6-libraries` (`passthru.tests.libraries`): ldd over the launcher and every `.so` and `bin/` program of
    the bundled JRE, fails on `not found`. Green. Negative test: a copy of a JRE library with an added NEEDED library that
    does not exist is reported as `not found` by the same filter.
  - `nix flake check --no-build`: all checks evaluate. Built by name: `readme-current`, `formatting`, `scripts-unit-tests`,
    `bitwig-studio6-libraries`: all green. NUR evaluation command of `build.yml`: exit 0, lists `bitwig-studio6`.
  - README table regenerated by `scripts/list/index.py`.
  - Not run locally: the full `nix flake check` and `nix-build ci.nix` (ci.nix builds muscriptor); both run on GitHub.
  - Step 2 (updater) not done: see open question 1. On this branch `scripts/updater/index.py --check bitwig-studio6` fails
    with `KeyError: 'owner'` (measured), because `main` has no `page-regex` source type yet.
- 2027-01-01, agent: updater (step 2), after `feat/toneboosters-archive` landed on `main`.
  - Merged `origin/main` (`e0fce09`) into the branch as merge `49bf866`. Conflict only in `nixpkgs-config.nix`: both branches
    added the same file; resolved with both package names in the `elem` list. `default.nix`, `overlays/default.nix`,
    `flake.nix` merged without conflict; `bitwig-studio6` is unfree, so `lib/free.nix` keeps it out of the public Cachix set.
  - The updater on `main` already reads `page-regex` (`update` in `scripts/updater/index.py`); nothing was added here, so
    the package's `version.json` is read as it is. No new updater code means no new updater test.
  - Tests: `python3 -m unittest discover -s scripts/updater -p 'test_*.py'`: 24 tests OK. `scripts/list`: 4 tests OK.
  - Dry run: `scripts/updater/index.py --check bitwig-studio6` prints `bitwig-studio6: 6.1.10 is current`; `--check` for all
    packages: bitwig-agent 0.10.3, bitwig-studio6 6.1.10, muscriptor 0.4.0, toneboosters-archive 2.1.8 are all current. The
    dry run wrote nothing.
  - After the merge, re-run: `nix flake check --no-build` passed; `readme-current`, `formatting`, `scripts-unit-tests`,
    `bitwig-studio6-libraries` and `.#bitwig-studio6` built; NUR evaluation exit 0; `nix fmt` changed nothing.
  - Not run locally: the full `nix flake check` and `nix-build ci.nix` (ci.nix builds muscriptor); both run on GitHub.

## 10. Open questions

1. Updater: resolved 2027-01-01. `feat/toneboosters-archive` is on `main` (`e0fce09`), the merge brought the `page-regex`
   source type, and the updater tests and dry run pass (see the progress log).
   Open point for later: `feat/audiogridder` changes `extension_hash` in `scripts/updater/index.py` to
   `release_asset_hash` with checksums (orchestrator, 2027-01-01). Not anticipated here; merge `origin/main` again when it
   lands on `main`, before the pull request.
2. Launcher wrapper: answered 2027-01-01 by the orchestrator: no. The launcher stays as in the replaced build, so the
   output stays identical. Open point for later: nixpkgs prefixes `LD_LIBRARY_PATH` with alsa-lib, fontconfig and freetype
   in the launcher (see the research entry). Revisit when the output no longer has to equal the replaced build.
