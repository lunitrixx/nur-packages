# AGENTS.md

Map of this repository for AI coding agents. Keep this file short.

## Project

- Name: `nur-packages`
- Purpose: Nix packages that nixpkgs does not have (`custom`), nixpkgs packages adjusted (`modified`) and packages
  patched for another platform (`support`). Usable as a flake input and as a NUR repository
  (`nur.repos.lunitrixx.<pkg>`).
- Scope: packages and package overrides only. No NixOS modules, no services, no machine configuration.
- Licence: MIT for the repository's own files; every package states its real licence in `meta.license`.

## Rules

- Public repository: never write a secret, a token, a private host, a company or customer name, or a path of one
  workstation into a file, a commit or a pull request.
- Every source is fetched at build time with `pkgs.fetch*` and a hash. No builtin fetchers (`builtins.fetchTarball`,
  `builtins.fetchGit`, `builtins.fetchurl`), no import from derivation, no network at runtime: the NUR evaluation
  runs in restricted mode.
- Build from the vendor's own build description (Dockerfile, `pyproject.toml`, lock files, Makefile) of the packaged
  version, read in the vendor repository and cited in the package. When the vendor publishes a Dockerfile or Compose
  file, store it unmodified under `docs/vendor-blueprints/<package>/<version>/` with a `SOURCE.md` (repository, tag,
  commit, paths, licence).
- Unfree packages are never pushed to the public Cachix cache: `ci.nix` selects only free packages (`lib/free.nix`),
  and a package that depends on an unfree derivation is not free.
- A package that depends on another Cachix cache, such as nix-community or devenv, names that cache in its pull
  request, so the owner adds it as an upstream of `lunitrixx` in the Cachix settings.
- Dependencies come from nixpkgs where nixpkgs has them; never vendor a second copy.
- Change dependencies only through the tool that owns the lock file. Every lock file is committed.
- Never commit to `main`; branches `feat/<topic>` or `fix/<topic>`; pull requests are squash-merged.
- Delete a branch at once when its pull request is merged or closed: on the forge (`fj pr merge ... -d`, `gh pr merge --delete-branch`
  or the checkbox in the merge dialog) and locally (`git branch -d <branch>`, `git fetch --prune`). A branch whose plan or work was
  replaced goes in the same session as its replacement. Only `main`, `backup/main-<date>` and open bot branches stay.
- Never bypass git hooks.
- English only in code, comments, commits and pull requests. No em or en dashes, no emojis.
- Comments explain why, never what.
- Packaging rules (finalAttrs, `with` scope, `lib.getExe`, `passthru.tests`, `meta`): `docs/PACKAGING.md`.

## Repository rules

- One package per branch and per pull request. The branch is `feat/<package>` or `fix/<package>`.
- Every package is `pkgs/<name>/default.nix` plus `pkgs/<name>/version.json`. Version, sources and hashes live only in
  `version.json`; `scripts/updater` keeps it current. A package whose source cannot be fetched uses the source type
  `manual`.
- A package that must run has a `passthru.startTest`; `scripts/start/index.py` runs it in a native NixOS container, one at a time.
- Code quality: `docs/PACKAGING.md`. Scripts use the Python standard library only, with `unittest` tests; no other
  runtime and no dependencies.
- A workflow change runs locally with `act` on the Podman socket before it is pushed. Online runs are red only for real
  faults.
- Modules (home-manager, NixOS) go to `modules/<name>/` only when a package needs configuration to be usable. Options
  have defaults and a `package` option; nothing is active without `enable`. No personal paths or names, no empty
  placeholders.
- Pre-commit hook (`.githooks/`, set by `nix develop`) runs `nix fmt` and `scripts/list/index.py`; `nix flake check` has `readme-current` (`index.py --check`) and `formatting`.
- Renovate (`renovate.json`) opens the pull requests for the pinned GitHub Actions and `flake.lock` and merges them once
  `check` is green. Package versions stay with `scripts/updater`.
- The scheduled update (`update.yml`) merges a version only after `scripts/updater/verify.py` has built it with its tests
  and `check.yml` has passed on the same commit. A package that fails stays on its old version and makes the run red.
- Never name another repository as the model or inspiration of this one, in any file, plan, commit or pull request.

## Plans

Multi-step work gets a plan in `docs/exec-plans/active/` before implementation, as `docs/PLANS.md` describes. Move it
to `docs/exec-plans/completed/` when the work is done.
