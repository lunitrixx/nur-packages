# Packaging rules

Every package in `pkgs/` follows these rules. Each rule names the nixpkgs manual section it follows, in the locked
nixpkgs (`nixos-unstable`, rev `0a961f2`, 2026-12-31). Where a fact comes from nixpkgs source and not the manual, the
rule says so.

## Derivations

- Use `stdenv.mkDerivation (finalAttrs: { ... })`, or `buildPythonApplication (finalAttrs: { ... })` for Python
  applications. Refer to the package's own attributes as `finalAttrs.version` and so on. Do not use `rec`: `rec` is
  not aware of `overrideAttrs`. Manual: `doc/stdenv/attributes.md`, "Fixed-point arguments of `mkDerivation`";
  `doc/languages-frameworks/python.section.md`, `buildPythonApplication`.
- Reference the package from its own attributes with `finalAttrs.finalPackage`, for example in `passthru.tests`.
  Manual: the same section of `attributes.md`.
- `strictDeps = true` for `stdenv.mkDerivation` and `runCommand` derivations. Python applications do not set it:
  `pkgs/development/interpreters/python/mk-python-derivation.nix` (nixpkgs source, line 158) already defaults it to
  `true`, and an explicit value prints a "redundant" warning.
- Build tools go in `nativeBuildInputs`; programs and libraries the result runs or links against go in `buildInputs`.
  A test that runs a program lists it in its `nativeBuildInputs`. Manual: `doc/stdenv/dependency-variables.md`.

## Scope of `with`

- `with <set>; [ ... ]` only when the list is the whole right-hand side, as in `build-system = with python3Packages;
  [ hatchling ];`.
- When a list is concatenated, put the `with` in parentheses: `(with python.pkgs; [ ... ]) ++ [ ... ]`. A `with` in front of
  `++` puts the other operand in scope as well.
- No `with pkgs;` or `with lib;` at file level. The nixpkgs manual states no rule on `with`; this scope rule is the
  repository's own, based on the Nix language rule that `with` scopes over the whole expression to its right.

## Source, version and hashes

- Version, source and hashes come only from `version.json`, read with `lib.importJSON ./version.json`. Nothing is
  repeated in Nix. Source: `lib.importJSON` is exported by `lib/default.nix` of the nixpkgs source; the manual has no reference page for it.
- Fetch every source with a fixed-output fetcher (`fetchFromGitHub`, `fetchurl`, `fetchPnpmDeps`, `fetchPypi`) and a
  hash. Do not use `builtins.fetchTarball`, `builtins.fetchGit` or `builtins.fetchurl`: they run at evaluation time.
  No import from derivation: the NUR evaluation runs in restricted mode. Manual:
  `doc/build-helpers/fetchers.chapter.md` (fetchers are fixed-output derivations); `doc/languages-frameworks/javascript.section.md`
  (`fetchPnpmDeps`, `pnpmConfigHook`, `pnpmBuildHook`).
- The fields of `version.json` that `scripts/updater` keeps current:
  - `source.line`, for example `"1.30"`: the `github-release` source follows only the releases of that line. `1.3`
    does not take `1.30.x`. Drafts and pre-releases are skipped unless `includePrereleases` is set. The release list is
    read up to five pages of 100, so a line that has fallen outside the newest 500 releases is an error, not a guess.
  - `source.platforms`: one entry per Nix system, `{ "asset": "name-{version}-....tar.gz", "hash": "sha256-..." }`. The
    asset name is a template with `{version}`; each hash is checked against the release's checksum manifest. A
    package with `platforms` has no `source.hash`, and it does not also name `source.asset`. All hashes are written
    together or not at all.
  - `dependencyHashes`: an object from the attribute path of a sub-derivation to its hash, for example
    `{ "goModules": "sha256-..." }` for `vendorHash` or `{ "web.npmDeps": "sha256-..." }` for `npmDepsHash`. The
    empty path is the package itself. The package reads its own entry, for example
    `(lib.importJSON ./version.json).dependencyHashes.goModules`. The updater writes a fake hash, builds the attribute
    and reads the real one from Nix's error, path after path. `pnpmDepsHash` is the same mechanism for the path `web`,
    written as its own field.
  - If any of these hashes cannot be read, `version.json` is written back as it was and the package is reported as
    failed.

## Meta

- Set `description`, `homepage`, `license` and `mainProgram` where the package has a program; `changelog` where upstream
  publishes one; `platforms` for the systems the package is built and tested on. `maintainers = [ ];` stays explicit
  and empty. Manual: `doc/stdenv/meta.chapter.md` (`mainProgram`, `platforms`, `changelog`, `maintainers`).
- `sourceProvenance` only when a shipped file is not built from source. Binaries are listed with the matching source
  type from `lib.sourceTypes`: `binaryNativeCode` for native machine code, `binaryBytecode` for bytecode such as a Java
  `.jar` file (the manual gives `.jar` as the example). Manual: `doc/stdenv/meta.chapter.md`, "Source provenance".
  Source: `lib/source-types.nix` of the nixpkgs source.

## Tests

- Tests go in `passthru.tests`, a set of derivations that build when the test passes. Manual:
  `doc/stdenv/passthru.chapter.md`, `passthru.tests`.
- Upstream tests that run during the build stay in the build's check phase (`nativeCheckInputs`, `pytestCheckHook`).
- A package that must run, not only build, sets `passthru.startTest` with `lib/start-test.nix`: a NixOS test that starts
  the package in a native container and checks its units, ports and a script. It is not in `passthru.tests`, because
  `nix flake check` would start a virtual machine for it. Run it with `scripts/start/index.py <name>`.

## Paths to programs

- Use `lib.getExe pkg` for a package with `meta.mainProgram`, and `lib.getExe' pkg "name"` for any other binary.
  Do not write `${pkg}/bin/name`. Manual: `doc/build-helpers/trivial-build-helpers.chapter.md` (`lib.getExe'`);
  `lib/meta.nix` of the nixpkgs source (`getExe`, `getExe'`).

## Packages of one base

- Packages that share a base share it. The common part stands once in `lib/<program>.nix`, and each package holds only
  its `version.json` and the deviations its own release needs, passed as arguments. `pkgs/php85` and `pkgs/php86` show
  the pattern: `lib/php.nix` builds both lines, and each package names its `version.json` and its own deviation.
- A build that nixpkgs has is called with `callPackage (path + "/...")`, not copied.
- A deviation goes into the shared file only when every package of the base needs it. A deviation that one release
  needs is passed by that package. Each deviation states why it is needed, and a test shows the effect.
- A deviation is removed when nixpkgs has fixed it. The test of the package shows whether it is still needed.
- A helper is written only when two packages use it.

## Comments

- A comment explains a decision: why a value is what it is, or what the upstream build does that the packaging copies.
  It does not describe the next line.
