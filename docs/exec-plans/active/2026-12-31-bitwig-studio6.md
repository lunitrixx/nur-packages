# Move bitwig-studio6 from nixified/nix-packages into this repository

Agent profile: claude-haiku
Status: running

## 1. Goal and non-goals

Owner, 2026-12-31: "Dann kannst du anfangen das Musik-Zeug aus nixified-nix-packages in meine NUR-Packages-Repo zu
übernehmen, aber nach dem neuen Muster bitte. Immer mit der version.json. Sollte klar sein." Then: "Das sind 4 Agenten und
4 PRs [...] Außerdem kannst du gleich schauen, ob es neuere Versionen gibt bei der Gelegenheit." And on the repository:
"die Scripts [...] nur den Aufbau, aber mit eigenem, besserem Code" (spelling corrected).

Goal: `bitwig-studio6` exists here in this repository's pattern (`pkgs/bitwig-studio6/default.nix` plus `pkgs/bitwig-studio6/version.json`,
registered in `default.nix` and `overlays/default.nix`, tests through `passthru.tests`, kept current by
`scripts/updater`), under the same attribute name, at the newest upstream version. One package, one branch
(`feat/bitwig-studio6`), one pull request. The other three music packages are separate branches with their own agents.

Acceptance criteria: the package builds here; its output has the same file list and identical plugin or program
binaries as the nix-packages build of the same version; its tests are carried over and green; `version.json` is read by
the package and read and written by the updater; the updater reports it current.

Non-goals: the other music packages; removing it from nixified/nix-packages; switching lunitrixx/nix-config to this
overlay (follow-up plans).

## 2. Current state (2026-12-31, measured by the orchestrator)

- Source: `~/cattery/cathouse/git.headfirst.cloud/nixified/nix-packages/pkgs/by-name/bi/bitwig-studio6/` at `952b6c9`;
  version there: 6.1.10.
- Newest upstream: 6.1.10 (download page, stable installer links, measured 2026-12-31: no newer stable).
- Tests to carry over: none exist (GUI, no headless entry point); add a check that the installed `bitwig-studio` launcher and the bundled JRE resolve all libraries (ldd, no "not found").

Facts shared by all four packages:
 (2026-12-31, measured by the orchestrator)

- Source repository: `git.headfirst.cloud/nixified/nix-packages` at `952b6c9` (2026-12-31), checked out at
  `~/cattery/cathouse/git.headfirst.cloud/nixified/nix-packages`. Packages under `pkgs/by-name/<xx>/<name>/package.nix`:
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
- Consumers: lunitrixx/nix-config uses `pkgs.audiogridder`, `pkgs.serum2`, `pkgs.toneboosters-archive` and
  `pkgs.bitwig-studio6` through the nix-packages overlay (`modules/home/audio-plugins`, `modules/home/bitwig`).


## 3. Research

Read the package, its patches, tests and its `upstreams.toml` entry in nix-packages, and `pkgs/muscriptor` and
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
3. Package and tests: `nix build .#bitwig-studio6 -L`; compare with the nix-packages build (`diff` of the file lists, `cmp` of the
   binaries); `nix build .#checks.x86_64-linux.<test>` green.
4. `nix fmt`, `nix flake check --no-build`, the checks of this package and of the scripts by name
   (`nix build .#checks.x86_64-linux.<name>`), and the NUR evaluation command of `.github/workflows/build.yml`, all
   green. Never run the full `nix flake check` or build `muscriptor` on this machine: it computes the torchaudio and
   torchcodec test suites for most of an hour. The full check runs on GitHub in the pull request.
5. Merge origin/main (other music branches and the formatter branch land in between; resolve conflicts in `default.nix`,
   `overlays/default.nix`, `README.md`, `scripts/` by keeping both sides), commit, push. No pull request. Do not run
   `act` and no VM tests: the orchestrator does.

## 7. Verification

- `nix build .#bitwig-studio6` and its tests green; comparison with nix-packages recorded.
- `nix flake check --no-build`, the named checks and the NUR evaluation green; the full check is green in the pull
  request.
- Updater dry run reports `bitwig-studio6` current (or manual for serum2).

## 8. Risks and rollback

Revert the merge; nothing consumes the package from here until the nix-config plan.

## 9. Progress log

- 2026-12-31: plan written by the orchestrator. Merge position 3 of 4 (toneboosters-archive, audiogridder,
  bitwig-studio6, serum2), after PR #5, `fix/bitwig-agent-root-builder` and `feat/editorconfig-formatter`.
- 2027-01-01: orchestrator: merged main; the full flake check is left to GitHub (owner's order to save power).

## 10. Open questions

None for the agent.
