# CI: give the NUR evaluation step a nixpkgs without NIX_PATH

Agent profile: claude-haiku
Status: review

## 1. Goal and non-goals

Owner, 2026-12-31, on the GitHub Actions list of this repository (all runs red): "warum sind die alle ro[t]".

Goal: the `check` job of `.github/workflows/build.yml` passes on `main` and on pull requests. Non-goals: other jobs,
new checks, caching.

Second goal, added by the owner during the task ("Und müssen die auf jedem branch laufen?"): no. Today `on: push:` has
no branch filter, so every push to every branch starts a 15-minute run, and a branch with a pull request runs twice
(push and pull_request). Triggers become `push` on `main` only and `pull_request`; a new push to a pull request cancels
its older run. Non-goals for this second goal: changing the `schedule` or `workflow_dispatch` triggers, and the `update`
job.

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

Triggers (second goal): `push` gets `branches: [main]`; `pull_request`, `schedule` and `workflow_dispatch` stay as they
were. A top-level `concurrency` block with group `${{ github.workflow }}-${{ github.ref }}` and
`cancel-in-progress: ${{ github.event_name == 'pull_request' }}`: a new push to a pull request cancels the older run of
that pull request, while runs on `main` and scheduled runs are never cancelled and queue behind each other.
Both changes are in the same commit as the step fix.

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
- 2026-12-31: step 1 done: `-I nixpkgs=` now takes `$nixpkgs` from `nix eval` of the locked flake input. Only the
  step's `run:` block changed in that part.
- 2026-12-31: step 2 done: the `run:` block was extracted from the YAML (lines of the step, PyYAML is not installed)
  and run with `env -u NIX_PATH bash`: exit 0.
- 2026-12-31: owner's second goal taken in: `push` limited to `main`, `concurrency` group per ref with
  `cancel-in-progress` for pull requests (see section 1 and 4). `act -l` parses the workflow with both jobs.
- 2026-12-31: step 3, `act -j check`: not usable here. The job stops at "Flake check" inside the container, because
  the worktree's `.git` file points into the main checkout, which the container does not mount
  (`failed to resolve path .../.git/worktrees/...`). The NUR step was not reached under `act`. Per the plan, step 2
  stands for it. Nothing was installed.
- 2026-12-31: `nix flake check --print-build-logs` run locally, exit 0 ("all checks passed"; aarch64-linux omitted by
  default, as on the local machine).
- 2026-12-31: reviewer subagent: this session has no `reviewer` agent type, so no independent review ran.
- 2026-12-31: `Status:` set to `review`; plan moved to `docs/exec-plans/completed/`. The pull request `check` job
  (section 7) is still to be confirmed after the push.
- 2026-12-31: owner rewrote the history of `main`; this branch was rebased onto it and force-pushed. The README
  commit (a credit line removed on the owner's order) became empty on the new base and was dropped. The CI commit
  is the branch's only commit ahead of `main`. Pushed to `origin/fix/ci-nur-eval-nixpkgs`; the PR is opened by the
  orchestrator, which is also where the `check` run starts (the push itself no longer triggers a run).
- 2026-12-31 evening, reopened: new step "Pin NIX_PATH to the flake lock" right after Install Nix writes
  `NIX_PATH=nixpkgs=<locked outPath>` to `$GITHUB_ENV`; the NUR evaluation lost its own `-I nixpkgs=` lookup and uses
  `<nixpkgs>` from NIX_PATH, so `ci.nix` and the NUR step share one source. Committed as `ea21e1b`.
- Local check of the reopened change, with `env -u NIX_PATH` for the pin step: the pin step wrote to a scratch
  GITHUB_ENV file and exit 0; the NUR step with that NIX_PATH exit 0; `nix-build ci.nix --no-out-link` exit 0
  (result `/nix/store/kxzi87qvfaxqph9v02nnqgg3r4dk4y1z-nur-packages-ci`).
- act: fresh clone of this branch (not the worktree), merged with `origin/fix/bitwig-agent-root-builder` in the clone
  only (merge commit `194f19f`, not pushed), `act -j check` with the podman socket (act 0.2.99, image
  catthehacker/ubuntu:act-24.04-20261229). Result: "Job succeeded", 0 failed steps. Steps: Pin NIX_PATH to the flake
  lock, Flake check (19.9 s), NUR evaluation, Build all packages, all success. Log: the scratch clone's `act.log`
  under the orchestrator's scratchpad. The job run is the check of section 7 for the branch's content; the PR's own
  `check` run is still to be confirmed after the push.
- README.md still shows the NUR command with `-I nixpkgs=<locked nixpkgs>`; that form still runs, so it was left as is.
- No changelog fragment: the repository has no changelog directory.
- Reviewer subagent: none in this session (see the earlier entry); no independent review ran for the reopened change.
- 2026-12-31 evening: `Status:` set to `review`; plan moved to `docs/exec-plans/completed/`; pushed to
  `origin/fix/ci-nur-eval-nixpkgs`.

## 10. Open questions

None.
- 2026-12-31 evening, orchestrator, reopened: act run (act 0.2.99, image catthehacker/ubuntu:act-24.04-20261229,
  rootful Podman) on main plus this branch plus fix/bitwig-agent-root-builder: Flake check and NUR evaluation green,
  but the next step "Build all packages" (`nix-build ci.nix --no-out-link`) fails with "file 'nixpkgs' was not found in
  the Nix search path": `ci.nix` defaults `pkgs ? import <nixpkgs> { }`, and the runner has no NIX_PATH. Same cause
  as the NUR step. Fix it once for the whole job (for example a first step that writes `NIX_PATH=nixpkgs=<flake-locked
  outPath>` to `$GITHUB_ENV`, then both steps use it) instead of a second copy of the eval line. Run the job with act
  from a fresh clone (not a worktree; act cannot read a worktree's .git file):
  `nix run nixpkgs#act -- -j check -P ubuntu-latest=catthehacker/ubuntu:act-24.04-20261229 --container-daemon-socket -`
  with DOCKER_HOST=unix:///run/podman/podman.sock, merged with origin/fix/bitwig-agent-root-builder; it must end in
  "Job succeeded". Log the act result here, move the plan back to completed, push.
