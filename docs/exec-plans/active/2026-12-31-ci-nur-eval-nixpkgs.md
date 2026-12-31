# CI: give the NUR evaluation step a nixpkgs without NIX_PATH

Agent profile: claude-haiku
Status: running

## 1. Goal and non-goals

Owner, 2026-12-31, on the GitHub Actions list of this repository (all runs red): "warum sind die alle ro[t]".

Goal: the `check` job of `.github/workflows/build.yml` passes on `main` and on pull requests. Non-goals: other jobs,
new checks, caching.

## 2. Current state (2026-12-31, measured by the orchestrator)

- Every run since #1 fails, always in the step "NUR evaluation" of job `check` (run 53015727601 on main, 7f980d1d).
  The other steps succeed; `update` is skipped.
- Log: `error: file 'nixpkgs' was not found in the Nix search path (add it using $NIX_PATH or -I)`, then
  `error: attribute 'callPackage' missing`.
- Cause: the step uses `-I nixpkgs=$(nix-instantiate --find-file nixpkgs)`, but `cachix/install-nix-action` v32.1.1
  is set up without `nix_path`, so the runner has no NIX_PATH and the substitution is empty.
- Reproduced locally: `env -u NIX_PATH nix-instantiate --find-file nixpkgs` fails the same way; with
  `-I nixpkgs=$(nix eval --raw --impure --expr '(builtins.getFlake (toString ./.)).inputs.nixpkgs.outPath')` the
  exact `nix-env ... --option restrict-eval true ...` command of the step succeeds.

## 3. Research

- Rejected: `nix_path: nixpkgs=channel:nixos-unstable` on install-nix-action. It evaluates against a moving channel
  instead of the locked nixpkgs every other step uses (the repository follows nix-base's nixpkgs).
- Chosen: take nixpkgs from the flake lock, as measured above.

## 4. Design

Replace the `-I nixpkgs=...` line of the step with the locked flake input (a shell variable set in the same step).
Nothing else changes.

## 5. Files to touch

- `.github/workflows/build.yml` (the one step)
- `README.md` or docs only if they describe the step
- This plan (progress log, then `docs/exec-plans/completed/`)

## 6. Steps

1. Edit the step. Outcome: diff touches only that step.
2. Run the step's command locally exactly as in the workflow, with `env -u NIX_PATH`. Outcome: exit 0.
3. Run the whole `check` job locally with `act` if it is available in the dev environment
   (`nix run nixpkgs#act -- -j check` needs a container runtime: if none is available, say so in the progress log and
   rely on step 2; do not install one). Outcome noted.
4. Commit, push the branch. Outcome: pushed, nothing ahead.

## 7. Verification

- Local: `env -u NIX_PATH` run of the step command exits 0.
- After push: the pull request's `check` job is green (`gh run list -R lunitrixx/nur-packages --branch
  fix/ci-nur-eval-nixpkgs`).

## 8. Risks and rollback

Only CI changes; revert the commit.

## 9. Progress log

- 2026-12-31: plan written by the orchestrator, cause reproduced locally.

## 10. Open questions

None.
