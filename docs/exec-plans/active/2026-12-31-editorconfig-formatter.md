# .editorconfig and a working nix fmt

Agent profile: claude-haiku
Status: running

## 1. Goal and non-goals

Owner, 2026-12-31: "außerdem muss da eine .editorconfig und der Nix-Formatter auch rein" (spelling corrected).

Goal: the repository has an `.editorconfig`, `nix fmt` formats the whole tree (Nix, Python, Markdown where a formatter
exists) without file arguments, and a flake check fails when a file is not formatted. Every file is formatted once in
this branch.

Non-goals: new linters beyond formatting; changing package contents.

## 2. Current state (2026-12-31, measured by the orchestrator)

- `flake.nix` line 52: `formatter = forAllSystems (system: (pkgsFor system).nixfmt);`. With nixfmt 1.5.0, `nix fmt`
  without file arguments reads stdin and aborts (reported by the bitwig-agent agent); formatting worked only file by
  file.
- No `.editorconfig`.
- nixpkgs of this flake: `treefmt` 2.6.0, `nixfmt` 1.5.0, `nixfmt-tree` 2.6.0, `ruff` 0.17.4.
- Python code: `scripts/updater/*.py`, `scripts/list/*.py`, `pkgs/muscriptor/serve-check.py`.

## 3. Research

- nixpkgs `nixfmt-tree` and `treefmt.withConfig` (read their definitions in the locked nixpkgs): a treefmt wrapper
  without a new flake input. Rejected: the `treefmt-nix` flake input (a new dependency for what nixpkgs already offers).
- ruff formatter for Python (`ruff format`), configured in `pyproject.toml`/`ruff.toml` only if a setting is needed.
- EditorConfig spec (<https://editorconfig.org>): `root = true`; UTF-8, LF, final newline, trim trailing whitespace
  (not for Markdown where two trailing spaces matter: check whether any file uses them), indentation per file type
  matching the existing files (Nix 2 spaces, Python 4, YAML 2, JSON 2 or as the files are).

## 4. Design

- `formatter` = `treefmt.withConfig` with nixfmt (`*.nix`) and ruff format (`*.py`); excludes generated or vendored
  files (`flake.lock`, `docs/vendor-blueprints/**`).
- `checks.<system>.formatting`: runs the same treefmt in `--ci` mode over a copy of the source; fails on a diff.
- `.editorconfig` as researched; values match what the formatters produce.
- Format the whole tree once in its own commit (`style: format the tree with nix fmt`).

## 5. Files to touch

- `flake.nix`, `.editorconfig` (new), formatter config file if treefmt needs one, every file the formatter changes
- `README.md`: one line on `nix fmt`
- This plan (progress log, then `docs/exec-plans/completed/`)

## 6. Steps

1. Research; findings in the progress log.
2. Formatter and check. Outcome: `nix fmt` exits 0 with no arguments.
3. Format commit. Outcome: a second `nix fmt` changes nothing; `nix build .#checks.x86_64-linux.formatting` green.
4. `nix flake check -L` and the NUR evaluation command of `.github/workflows/build.yml` green; commit; push. No pull
   request, no `act` (the orchestrator runs it).

## 7. Verification

- `nix fmt && git status --porcelain` prints nothing on a formatted tree.
- Unformatted file test: indent a line in a `.nix` file wrongly, `nix build .#checks.x86_64-linux.formatting` fails;
  revert.
- `nix flake check -L` green.

## 8. Risks and rollback

The format commit touches many files and conflicts with open branches: it merges first, the music branches merge
origin/main afterwards. Rollback: revert.

## 9. Progress log

- 2026-12-31: plan written by the orchestrator. Merge order: after PR #5 and `fix/bitwig-agent-root-builder`, before
  the four music branches.

## 10. Open questions

None.
