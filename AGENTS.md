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
- Dependencies come from nixpkgs where nixpkgs has them; never vendor a second copy.
- Change dependencies only through the tool that owns the lock file. Every lock file is committed.
- Never commit to `main`; branches `feat/<topic>` or `fix/<topic>`; pull requests are squash-merged.
- Never bypass git hooks.
- English only in code, comments, commits and pull requests. No em or en dashes, no emojis.
- Comments explain why, never what.
- Renovate (`renovate.json`) opens the pull requests for the pinned GitHub Actions and `flake.lock` and merges them once
  `check` is green. Package versions stay with `scripts/updater`.

## Plans

Multi-step work gets a plan in `docs/exec-plans/active/` before implementation, as `docs/PLANS.md` describes. Move it
to `docs/exec-plans/completed/` when the work is done.
