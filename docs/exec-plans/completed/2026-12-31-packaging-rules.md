# Packaging rules and their application to muscriptor and bitwig-agent

Status: review

## 1. Goal and non-goals

Goal: the packaging rules of this repository are written down in `docs/PACKAGING.md`, each rule with the nixpkgs manual
section it follows, and `pkgs/muscriptor` and `pkgs/bitwig-agent` follow them. Both build and their `passthru.tests`
pass. `README.md` and `AGENTS.md` link the document.

Non-goals: changing the versions or hashes in `version.json`; changing what the packages install; new packages; the
updater scripts; the `overlays/` and `default.nix` structure.

## 2. Current state (2026-12-31, measured in this worktree)

- `pkgs/muscriptor/default.nix`: `stdenv.mkDerivation` without `finalAttrs` for `web`; `let package = ...; in package`;
  `with python.pkgs;` followed by `++` (the `with` scope covers the concatenation); `${musescore}/bin/mscore` as a
  hand-written path; no `meta.platforms`, no `meta.maintainers`; `passthru.tests.serve` takes the package by value.
  `serve-check.nix` runs `${.../bin/python3}` and `${muscriptor}/bin/muscriptor` as plain interpolations, with no
  `nativeBuildInputs`.
- `pkgs/bitwig-agent/default.nix`: `let package = ...; in package`; `with python3Packages;` followed by `++ [ git librsvg ]`
  in `nativeCheckInputs`; `passthru.tests.smoke` takes the package by value; no `sourceProvenance`.
  `check.nix` runs `${bitwig-agent}/bin/...` as plain interpolations, no `nativeBuildInputs` for `bitwig-agent`.
- Locked nixpkgs `0a961f2`: `lib.sourceTypes` has `fromSource`, `binaryNativeCode`, `binaryBytecode`, `binaryFirmware`,
  `obfuscatedCode` (`lib/source-types.nix`).
- The bitwig extension `BitwigAgent.bwextension` is a zip of Java `.class` files (checked with `unzip -l` on the built
  package, 2026-12-31): bytecode, not native code.
- `mk-python-derivation.nix` (locked nixpkgs) defaults `strictDeps` to `true` and warns when a Python package sets it
  explicitly ("redundant").

## 3. Research

Sources: the nixpkgs manual in the locked nixpkgs (`doc/` of the store path of `nixpkgs`), and its source for what the manual
does not state. The URLs of the manual sections are in `docs/PACKAGING.md` once written.

- `finalAttrs`, no `rec`: `doc/stdenv/attributes.md` ("Fixed-point arguments of `mkDerivation`"), and
  `doc/languages-frameworks/python.section.md` (`buildPythonApplication` with `(finalAttrs: ...)`).
- `strictDeps`, `nativeBuildInputs` and `buildInputs`: `doc/stdenv/dependency-variables.md`. Python: the default is
  set in `pkgs/development/interpreters/python/mk-python-derivation.nix` (line 158, source, not manual).
- `meta`: `doc/stdenv/meta.chapter.md` (`mainProgram`, `platforms`, `changelog`, `maintainers`, `sourceProvenance` and
  `lib.sourceTypes.binaryBytecode`, which names Java `.jar` files).
- `passthru.tests`: `doc/stdenv/passthru.chapter.md` (`passthru.tests`).
- `lib.getExe` and `lib.getExe'`: `lib/meta.nix`; manual example in `doc/build-helpers/trivial-build-helpers.chapter.md`.
- `lib.importJSON`: `lib/default.nix` (exported in the `lib` attribute set).
- Fetchers and no `builtins.fetch*`: `doc/build-helpers/fetchers.chapter.md` (fetchers are fixed-output derivations;
  `builtins.fetch*` run at evaluation time).
- pnpm: `doc/languages-frameworks/javascript.section.md` (`fetchPnpmDeps`, `pnpmConfigHook`, `pnpmBuildHook`).

Rejected alternatives:
- `sourceProvenance = [ lib.sourceTypes.binaryNativeCode ]` for the extension: a Java archive is bytecode; the manual
  names `.jar` files for `binaryBytecode`.
- `strictDeps = true` on the Python packages: nixpkgs already sets it, and an explicit value only prints a warning.
- `makeBinaryWrapper` instead of `makeWrapper` for muscriptor: a shell `makeWrapper` with the existing `makeWrapperArgs`
  works and is not part of the owner's rules; changing it adds risk without a rule behind it.

## 4. Design

- `pkgs/<name>/default.nix` takes `(finalAttrs: { ... })` for every derivation, including the Python applications and the
  web sub-derivation. The `let package = ...; in package` wrapper goes; `passthru.tests` take `finalAttrs.finalPackage`.
- `with` only as `with <set>; [ ... ]` where the list is the whole right-hand side, or inside parentheses:
  `(with python.pkgs; [ ... ]) ++ [ ... ]`.
- `version`, `src` and hashes only from `version.json` through `lib.importJSON`, as today; no new constants.
- `strictDeps`: set for `stdenv.mkDerivation` and `runCommand` derivations that use a builder hook; not set on Python
  applications (nixpkgs default).
- Build tools in `nativeBuildInputs`; programs that the wrapper or the runtime uses in `buildInputs`
  (`fluidsynth`, `musescore`). Test derivations get the program they run in `nativeBuildInputs`.
- Paths of programs: `lib.getExe` for programs with `meta.mainProgram`, `lib.getExe'` otherwise.
- `meta`: `description`, `homepage`, `changelog`, `license`, `mainProgram`, `platforms`, `maintainers = [ ];`.
  `sourceProvenance` only where a shipped file is not built from source: bitwig-agent ships a Java extension
  (`[ lib.sourceTypes.fromSource lib.sourceTypes.binaryBytecode ]`). muscriptor ships only its own code and its web
  build, so it gets no `sourceProvenance`.
- `meta.platforms = lib.platforms.linux` for both: the flake builds and tests only Linux systems, and the rule is a
  statement of what is tested. Muscriptor was not tested on Darwin.

## 5. Files to touch

- `docs/PACKAGING.md` (new): the rules, each with its manual reference.
- `README.md`: one link to `docs/PACKAGING.md` in the Development section.
- `AGENTS.md`: one link line under Rules.
- `pkgs/muscriptor/default.nix`, `pkgs/muscriptor/serve-check.nix`: the rules above.
- `pkgs/bitwig-agent/default.nix`, `pkgs/bitwig-agent/check.nix`: the rules above.

## 6. Steps

1. Write this plan and commit it (`docs(plans): ...`). Outcome: the plan is in the branch.
2. Write `docs/PACKAGING.md`, link it from `README.md` and `AGENTS.md`. Outcome: `nix flake check` green; NUR evaluation
   green; commit `docs: add packaging rules`.
3. Refactor both packages (separate commit `refactor: follow the packaging rules in muscriptor and bitwig-agent`).
   Outcome: both packages build; `nix build .#checks.x86_64-linux.<pkg>-<test>` green for the tests in `passthru.tests`.
4. `nix flake check -L`, `nix-build ci.nix`, NUR evaluation, `nix fmt` no change. Move the plan to `completed/`
   with the progress log, status `review`.

## 7. Verification

- `nix flake check --print-build-logs` exits 0 (x86_64-linux).
- `nix build .#muscriptor .#bitwig-agent` and `nix build .#checks.x86_64-linux.muscriptor-serve .#checks.x86_64-linux.bitwig-agent-smoke`
  exit 0.
- `nix-build ci.nix --no-out-link` exits 0.
- NUR evaluation command of `build.yml` exits 0 (restricted eval).
- `nix fmt` changes nothing.
- Before and after comparison: `nix path-info -r` closure of each package is the same set of store paths, apart from the
  derivation names of the web sub-derivation if its name changes. Recorded in the progress log.
- Each rule of `docs/PACKAGING.md` is checked against the diff; `grep -n 'rec\b\|with pkgs;\|with lib;\|/bin/' pkgs/*/*.nix`
  finds nothing that breaks a rule.

## 8. Risks and rollback

- Refactoring `finalAttrs` changes the derivation attributes passed to `overrideAttrs`; the checks above catch a
  broken override. Rollback: `git revert` of the refactor commit.
- The muscriptor web build and its pnpm store hash do not change, since the source and `fetcherVersion` are unchanged;
  a changed `pnpmDepsHash` would show as a fetch mismatch at build time.
- Building muscriptor pulls torch; if the binary cache lacks it, the build takes long. Recorded in the log if so.

## 9. Progress log

- 2026-12-31: plan written. Research of the locked nixpkgs manual done (see section 3); the owner's rule
  "`sourceProvenance` = `binaryNativeCode`" is replaced by `binaryBytecode` for the Java extension, with the reason in
  section 3.

- 2026-12-31, docs: `docs/PACKAGING.md` written with the manual references (commit `ebc9820`), linked from README and
  AGENTS.md. Two references could not be found in the manual and are stated as such in the document: the `with` scope
  rule (repository rule, the manual has none) and `lib.importJSON` (exported by `lib/default.nix`, no manual page).
- 2026-12-31, deviations from the owner's list: `sourceProvenance` for bitwig-agent is `binaryBytecode`, not
  `binaryNativeCode`: the extension is a zip of Java `.class` files, and the manual names Java `.jar` for
  `binaryBytecode`. Python packages do not set `strictDeps`: mk-python-derivation.nix defaults it to true and warns on an
  explicit value. `maintainers = [ ];` set explicitly. `platforms = lib.platforms.linux` for both (the flake builds and
  tests Linux systems only).
- 2026-12-31, refactor (commit `0b1586b`, follow-up `5650b7c` removes a named recipe from a comment in bitwig-agent):
  `finalAttrs` in both packages and in the web build; no `rec`; `lib.getExe` and `lib.getExe'` in the tests and the
  wrapper; `with` only as a whole list or in parentheses; test derivations list their programs in `nativeBuildInputs`;
  muscriptor's fluidsynth and musescore in `buildInputs`; `passthru.tests` take `finalAttrs.finalPackage`.
- 2026-12-31, verified: `nix build .#muscriptor .#bitwig-agent` exit 0; `checks.x86_64-linux.bitwig-agent-smoke` exit 0;
  `checks.x86_64-linux.muscriptor-serve` exit 0 (serve test, python env built); `nix flake check` exit 0; `nix-build ci.nix`
  exit 0; NUR evaluation exit 0; `nix fmt` changes nothing; aarch64 `drvPath` evaluates for both packages.
  Runtime closures: 401 store paths for muscriptor and 112 for bitwig-agent before and after; the same package names in
  both (compared with the hash removed). The muscriptor store path changed because its derivation changed (buildInputs);
  the wrapper's PATH lines are in a different order because the `dependencies` list is ordered differently.
- 2026-12-31, not done: no reviewer subagent available (no `reviewer` type in this agent's tools). No browser output.
  The owner's second order (AGENTS.md "Repository rules", commit `1c31933`) is in the branch.

## 10. Open questions

None.
