# Pre-commit hook and README package table check

Status: review

## 1. Goal and non-goals

Goal: a commit that adds or changes a package also updates the package table in `README.md`. A `.githooks/pre-commit`
hook runs `nix fmt` and the table generator and restages what it changed. `nix develop` sets the hook path. A flake
check `readme-current` fails when the table in `README.md` does not match the packages.

Non-goals: a second formatter or linter; changes to package contents; the nightly `update` job (it keeps running as is).

## 2. Current state (2026-12-31)

- `scripts/list/index.py` writes the table from `nix eval --json .#packages.<system>` with an `--apply` expression that
  lives in the Python file. It has no check mode.
- No `.githooks/`, no `devShells` output, `core.hooksPath` unset.
- `nix flake check` cannot run `nix eval` inside a build (the sandbox has no evaluator access to the flake).

## 3. Research

- Nix store path of the flake's own source: a `./.` path in `flake.nix` is the source copy, which contains `README.md`
  and `scripts/`. Manual: `doc/stdenv/`, and the Nix language reference on path values (nix.dev).
- `git config core.hooksPath` with a relative path is resolved from the working tree top level, which is where git
  runs pre-commit hooks. Git documentation: `git help config` (core.hooksPath), `git help githooks`.
- `mkShell` with `shellHook`: `doc/build-helpers/special/mkshell.section.md` in the locked nixpkgs.

Rejected alternatives:
- Calling `nix eval` from inside `readme-current`: not allowed in a build.
- Generating the table in Nix: it would move the Markdown rendering out of Python; the script stays the one renderer.
- A build.yml step instead of a flake check: possible, but the flake check runs under `nix flake check`, which the
  workflow already runs; the workflow stays unchanged.

## 4. Design

- `scripts/list/extract.nix`: the per-package metadata expression, moved out of `index.py`. `index.py` reads this file and
  passes it to `nix eval --apply`. The flake check imports the same file at evaluation time.
- `scripts/list/index.py`:
  - `--check`: exit 1 when the table between the markers differs from the generated one; prints how to fix it.
  - `--packages-json FILE`: take the metadata from a JSON file instead of `nix eval`. Used by the check.
- `checks.<system>.readme-current`: writes `packages.json` with `builtins.toJSON (import ./scripts/list/extract.nix
  self.packages.<system>)` and runs `index.py --check --packages-json` on the source tree. Evaluation only; no build of
  the packages.
- `devShells.<system>.default`: `python3`, `nix`, `git`, `treefmtFor system`, `ruff`, `nixfmt`. The `shellHook` sets
  `core.hooksPath` to `.githooks` when the shell runs in this repository (checked by `flake.nix` and `.githooks/pre-commit`
  existing in the top level), idempotently.
- `.githooks/pre-commit` (bash, `set -euo pipefail`): `nix fmt`, `python3 scripts/list/index.py`, then
  `git add -- README.md <files staged before the hook ran>`. Uses `git diff --cached -z --diff-filter=ACMR` to list them.
- README: one line that `nix develop` installs the hook. AGENTS.md: one line in "Repository rules".

## 5. Files to touch

- `flake.nix`: `devShells`, `checks.readme-current`.
- `scripts/list/extract.nix` (new), `scripts/list/index.py`, `scripts/list/test_index.py`.
- `.githooks/pre-commit` (new, executable).
- `README.md`, `AGENTS.md`.
- This plan.

## 6. Steps

1. Plan committed. (done)
2. Extract the expression and add `--check` and `--packages-json` with unit tests. Outcome: `python3 -m unittest` green; the
   current README passes `--check`.
3. `checks.readme-current` and `devShells.default`. Outcome: `nix flake check` green; `nix develop -c true` works.
4. Hook and its install through the shell hook. Outcome: a test commit in a scratch clone of this repo (not pushed) runs
   the hook; stale table is restaged; hook failure aborts the commit.
5. README and AGENTS.md lines; commit `feat: pre-commit hook and README check`.

## 7. Verification

- `python3 -m unittest discover -s scripts/list -p 'test_*.py'` exit 0.
- `python3 scripts/list/index.py --check` exit 0 on the current tree; exit 1 after editing a README row by hand.
- `nix build .#checks.x86_64-linux.readme-current` exit 0; with a hand-edited README row it fails.
- `nix flake check --print-build-logs` exit 0; `nix fmt` changes nothing.
- Hook test in a scratch clone: stage a package change, commit, README row appears in the commit; a failing `nix fmt`
  (simulated by an unformatted file that the formatter rejects) aborts.
- NUR evaluation command exit 0.

## 8. Risks and rollback

- The hook runs `nix fmt` on the whole tree on each commit; slow on a cold store. Accepted for the formatter guarantee.
- `core.hooksPath` changes the hooks of every worktree of the repository. Rollback: `git config --unset core.hooksPath`.
- Metadata rendered at evaluation time must match `nix eval` output; the same file is used by both paths.

## 9. Progress log

- 2026-12-31: plan written.

- 2026-12-31, done (commit `41273f9`): `scripts/list/extract.nix` holds the metadata expression, read by `index.py`
  (`nix eval`) and imported by `checks.readme-current` at evaluation time. `index.py --check` and `--packages-json`;
  unit tests `Check` in `scripts/list/test_index.py` (current passes, stale fails). `devShells.default` with python3,
  nix, git, the branch's treefmt, ruff and nixfmt; its shell hook sets `core.hooksPath` only when `.githooks/pre-commit`
  exists in the top-level tree. `.githooks/pre-commit`: `nix fmt`, the generator, restage of README and of the files
  staged before the hook ran.
- 2026-12-31, verified: list unit tests OK (4 tests); `index.py --check` exit 0 on the tree; `nix build
  .#checks.x86_64-linux.readme-current` exit 0, and exit 1 with one hand-edited README row (the row was restored from a
  backup, the working tree matches HEAD again); `nix flake check` exit 0; `nix develop -c` gives treefmt v2.6.0 and
  `core.hooksPath = .githooks`. The real commit `41273f9` ran the hook (fmt, generator, restage).
  Scratch clone of HEAD: a package description change committed; the README row changed in the same commit (`6a671f4`).
  A staged file nixfmt cannot parse: commit aborted with exit 1 and the formatter error.
- 2026-12-31, deviation: the readme check is a flake check, not a step in build.yml. It needs only the metadata
  expression, so it runs inside the sandbox; `nix flake check` already runs in the `check` job.
- 2026-12-31, not run: `act` (the orchestrator runs it). No reviewer subagent available to this agent.

## 10. Open questions

None.
