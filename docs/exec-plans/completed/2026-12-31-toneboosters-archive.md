# Move toneboosters-archive from the old package repository into this repository

Agent profile: claude-haiku
Status: review

## 1. Goal and non-goals

Owner, 2026-12-31: "Dann kannst du anfangen das Musik-Zeug aus dem alten Paket-Repository in meine NUR-Packages-Repo zu
übernehmen, aber nach dem neuen Muster bitte. Immer mit der version.json. Sollte klar sein." Then: "Das sind 4 Agenten und
4 PRs [...] Außerdem kannst du gleich schauen, ob es neuere Versionen gibt bei der Gelegenheit." And on the repository:
"die Scripts [...] nur den Aufbau, aber mit eigenem, besserem Code" (spelling corrected).

Goal: `toneboosters-archive` exists here in this repository's pattern (`pkgs/toneboosters-archive/default.nix` plus `pkgs/toneboosters-archive/version.json`,
registered in `default.nix` and `overlays/default.nix`, tests through `passthru.tests`, kept current by
`scripts/updater`), under the same attribute name, at the newest upstream version. One package, one branch
(`feat/toneboosters-archive`), one pull request. The other three music packages are separate branches with their own agents.

Acceptance criteria: the package builds here; its output has the same file list and identical plugin or program
binaries as the old package repository build of the same version; its tests are carried over and green; `version.json` is read by
the package and read and written by the updater; the updater reports it current.

Non-goals: the other music packages; removing it from the old package repository; switching the owner's system configuration to this
overlay (follow-up plans).

## 2. Current state (2026-12-31, measured by the orchestrator)

- Source: the old package repository repository (private checkout of the orchestrator, see below) at `952b6c9`, path
  `pkgs/by-name/to/toneboosters-archive/`; version there: 2.1.8.
- Newest upstream: 2.1.8 (changelog page, measured 2026-12-31: no newer archive).
- Tests to carry over: the smoke check of `modules/flake/checks/smoke-tests.nix` (entry `toneboosters-archive`).

Facts shared by all four packages:
 (2026-12-31, measured by the orchestrator)

- Source repository: the old package repository repository of the orchestrator's private host, at `952b6c9` (2026-12-31); its
  checkout path is not recorded here (public repository). Packages under `pkgs/by-name/<xx>/<name>/package.nix`:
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

Updater: Add the source type `page-regex` to `scripts/updater` (fields `url`, `regex`, `urlTemplate`, optional `userAgent`), with tests. bitwig-studio6 reuses it after this branch is merged.

## 5. Files to touch

- `pkgs/toneboosters-archive/` (new: `default.nix`, `version.json`, patches and test files as needed)
- `default.nix`, `overlays/default.nix`, `ci.nix` and `flake.nix` only where needed
- `scripts/updater/index.py`, `scripts/updater/test_index.py`, `scripts/list/index.py` where the design says so
- `README.md` (package table)
- This plan (progress log, then `docs/exec-plans/completed/`)

## 6. Steps

1. Research; findings with file references in the progress log.
2. Updater change with tests: `python3 -m unittest discover -s scripts/updater` green.
3. Package and tests: `nix build .#toneboosters-archive -L`; compare with the old package repository build (`diff` of the file lists, `cmp` of the
   binaries); `nix build .#checks.x86_64-linux.<test>` green.
4. `nix fmt` (if the formatter branch has landed on main, after merging origin/main), `nix flake check -L` and the NUR
   evaluation command of `.github/workflows/build.yml`, all green.
5. Merge origin/main (other music branches and the formatter branch land in between; resolve conflicts in `default.nix`,
   `overlays/default.nix`, `README.md`, `scripts/` by keeping both sides), commit, push. No pull request. Do not run
   `act` and no VM tests: the orchestrator does.

## 7. Verification

- `nix build .#toneboosters-archive` and its tests green; comparison with the old package repository recorded.
- `nix flake check -L` and the NUR evaluation green.
- Updater dry run reports `toneboosters-archive` current (or manual for serum2).

## 8. Risks and rollback

Revert the merge; nothing consumes the package from here until the plan for the owner's system configuration.

## 9. Progress log

- 2026-12-31: plan written by the orchestrator. Merge position 1 of 4 (toneboosters-archive, audiogridder,
  bitwig-studio6, serum2), after PR #5, `fix/bitwig-agent-root-builder` and `feat/editorconfig-formatter`.
- 2026-12-31, step 1, research (measured by the agent):
  - old package repository at `952b6c9`: `package.nix` (`fetchurl` with `curlOptsList` user agent), smoke entry in
    `modules/flake/checks/smoke-tests.nix` (ldd over `lib/vst/*.so` and `lib/vst3/*.vst3`), `pkgs/upstreams.toml`
    page regex on the changelog. Version there 2.1.8.
  - Changelog `https://www.toneboosters.com/changelog.html`: the only archive it names is `TB_Archive_v2.1.8`; newest
    upstream 2.1.8.
  - The vendor site answers the default user agent with 403, both for the changelog page and for the archive
    (`curl` and Python `urllib` defaults). With `Mozilla/5.0 (X11; Linux x86_64)` both answer 200. So the user agent
    is data in `version.json` (`source.userAgent`), and the updater downloads the archive itself: `nix store
    prefetch-file` cannot send headers.
  - Archive `TB_Archive_v2.1.8_linux.tar.gz`: 255,301,877 bytes, SRI `sha256-aJ9itDLr...sZg=` (computed by the agent,
    equal to the old package repository hash). Contents: 17 VST2 `.so`, 17 VST3 bundles, 17 programs in `app/`, `readme.txt`
    (not installed, as in old package repository).
  - nixpkgs of `flake.lock` (rev `0a961f2`): `hasAttr "toneboosters-archive"` is false, so `packageType = "custom"`.
  - Unfree: without configuration the build stops with nixpkgs' unfree error (seen with the old package repository reference).
    Rejected: global `allowUnfree = true` (it reaches every package of the flake's `pkgs`). Chosen:
    `nixpkgs-config.nix` with `allowUnfreePredicate` that names `toneboosters-archive` by `pname`; used by `flake.nix`
    (`pkgsFor`), `default.nix` and `ci.nix`. The NUR evaluation uses its own `pkgs` and needs no configuration
    (exit 0). The README tells consumers to allow the package by name.
  - Licence: `lib.licenses.unfree` with `sourceProvenance = [ lib.sourceTypes.binaryNativeCode ]`, as in
    old package repository.
  - Rejected: a `builtins.fetchurl` for the hash (forbidden by AGENTS.md); a release tag source (the vendor has none).
- 2026-12-31, packaging rules of the owner, applied to this package (read in the locked nixpkgs manual, `doc/`):
  - `stdenv.mkDerivation (finalAttrs: ...)`, `passthru.finalPackage` for the test: `stdenv/attributes.md`, section
    "Fixed-point arguments of `mkDerivation`"; no `rec`, no `with` at file level.
  - `strictDeps = true`: `stdenv/dependency-variables.md`, `strictDeps`; `mkDerivation` does not enable it by default.
  - `autoPatchelfHook` in `nativeBuildInputs`, the libraries in `buildInputs`: `stdenv/dependencies.md`, "Reference"
    and `stdenv/dependency-variables.md`, `nativeBuildInputs`.
  - `version`, `url`, `hash`, `userAgent` only from `version.json` (`lib.importJSON`); `meta.changelog` is
    `source.url`, so the changelog URL is not written twice.
  - `meta`: `description`, `homepage`, `changelog`, `license`, `sourceProvenance`, `platforms`, `maintainers = [ ]`,
    `mainProgram` (`stdenv/meta.chapter.md`, "Standard meta-attributes" and "Source provenance").
  - Tests in `passthru.tests.smoke` (`build-helpers/testers.chapter.md`, `stdenv/attributes.md`, `passthru.tests`).
  - `lib.getExe`/`getExe'`: not needed; the smoke check names library paths, not programs
    (`build-helpers/trivial-build-helpers.chapter.md`, `lib.getExe'`, for programs).
  - Comments: decisions only. The updater's `file_hash` says why it is not `prefetch-file`.
  - Not applied here: `bitwig-agent` and `muscriptor` have no `maintainers` and no `strictDeps`. They belong to their
    own packaging plans and were not changed in this branch.
- 2026-12-31, step 2, updater: `scripts/updater/index.py` gets the source type `page-regex` (`url`, `regex`,
  `urlTemplate`, optional `userAgent`). The newest version is the largest version among all matches of the first group;
  the archive hash is the SHA-256 of the downloaded bytes (SRI). `github-release` is unchanged in behaviour (its
  `tag` is now `tagPrefix + version`, the same string). Tests: `python3 -m unittest discover -s scripts/updater -p
  'test_*.py'`: 24 tests, OK (new: page version order, user agent, no match, group missing, file hash, update of
  version, hash, and an unchanged version). Live: `python3 scripts/updater/index.py --check` prints
  `toneboosters-archive: 2.1.8 is current`, and `bitwig-agent`, `muscriptor` current; exit 0.
- 2026-12-31, step 3, package: `nix build .#toneboosters-archive` builds (auto-patchelf: 0 unsatisfied dependencies).
  Comparison with old package repository: the reference is the old package repository `package.nix` built with the same nixpkgs lock and
  `allowUnfree` (store path `1wx42vmj...`, before `strictDeps` was set). The output of this repository has a different
  store path after `strictDeps` (`w130wc3v...`), because the derivation changed. Content compared with `diff -r`: no
  difference in content, modes or links; the listing of paths, modes and sizes has the same MD5. The file list has
  141 entries (directories included). Plugins: 17 VST2 and 17 VST3 libraries.
  Smoke check `checks.x86_64-linux.toneboosters-archive-smoke`: built, `ldd` over all 34 libraries gives 1564 lines,
  0 "not found". The program `TB_Equalizer_v4` and the other programs were not started (they need an X display);
  `ldd` on a VST2 plugin lists `libasound`, `libfontconfig`, `libfreetype` from the store.
- 2026-12-31, step 4, checks: `nix flake check -L` exit 0 (updater 24 tests, list 2 tests, all packages, smoke).
  NUR evaluation (the command of `build.yml`, with `-I "$PWD"`) exit 0. `nix-build ci.nix` exit 0.
  `nix fmt` was not run: the formatter branch has not landed on `main`. Instead `nixfmt --check` (nixfmt from the
  locked nixpkgs) on every changed Nix file: exit 0. `README.md` regenerated by `scripts/list/index.py`: new row
  `toneboosters-archive | custom | 2.1.8 | ... | unfree`.
- 2026-12-31, changelog fragment: the repository has no changelog directory, so none is added.
- 2026-12-31, reviewer: no `reviewer` agent type exists in this session; no review ran.
- 2026-12-31, step 5, merge: `origin/main` is `8bb8ca9`, already contained in this branch; the other branches
  (PR #5, `fix/bitwig-agent-root-builder`, `feat/editorconfig-formatter`) have not landed, so there is no merge to do.
- 2026-12-31, plan hygiene: the plan named a private host and a path of the orchestrator's workstation. Both are
  replaced by a neutral wording in this file. The earlier plan commits on this branch still contain them; they are
  squashed when the pull request merges.

## 10. Open questions

None for the agent.
