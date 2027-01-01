# Scheduled package updates: build first, merge only when green

Agent profile: claude-haiku
Status: running

## 1. Goal and non-goals

Owner, 2026-12-31, on the proposal "the job builds every changed package with its tests before it opens anything; if
all is green it opens the pull request and squash-merges it itself; if something is red, no pull request, the broken
package stays on its old version and the run shows which one": "Ja bitte beides".

Goal: the scheduled `update` job of `.github/workflows/update.yml` never puts an unbuilt or broken package version on
`main`, and never leaves an unchecked pull request open. A green update ends as one squash commit
"chore: update packages (#N)" on main; a red package is reverted to its old version in the job and named in the run
summary; the rest still goes through.

Non-goals: Renovate (branch `feat/renovate`); new packages; changing `scripts/updater` beyond what the job needs.

## 2. Current state (2026-12-31)

- Job `update` (`needs: check`, on `schedule` 05:17 UTC and `workflow_dispatch`): runs `scripts/updater/index.py`,
  `scripts/list/index.py`, then commits to `chore/update-packages` and opens a pull request with `GITHUB_TOKEN`.
- It builds nothing. A pull request opened with `GITHUB_TOKEN` starts no workflow run (GitHub docs, "Triggering a
  workflow from a workflow"), so that pull request is never checked.
- The ruleset `protect-main` requires a pull request and squash merges; the orchestrator adds `check` as a required
  status check after the CI fix (PR #5) is merged. A pull request from this job then has no `check` run unless the job
  provides one.

## 2a. Changes since this plan was written (orchestrator, 2027-01-01; they win over the text above and below)

- The owner gave the go on 2027-01-01 and asked that the workflow is tested with `act` first. Nothing is pushed before
  the local run is green.
- The workflows are split: `check.yml` (job `check`: pull requests, daily, by hand) and `update.yml` (job `update`, daily
  06:47 UTC, by hand; no `needs: check` any more). The ruleset requires `check` and an up-to-date branch.
- Packages on `main`: audiogridder, bitwig-agent, bitwig-studio6, muscriptor, serum2, toneboosters-archive. `serum2` has
  a `manual` source and the updater skips it. Unfree packages are built here but never pushed: the Cachix push uses only
  `ci.nix` (`lib/free.nix`). `check.yml` shows how the cache is read and how the free set is pushed.
- Merging with `GITHUB_TOKEN` starts no run on `main` either. Say in the plan whether the packages of a merged update
  reach Cachix with the next daily `check` run, or push them in the job the same way as `check.yml`.
- Local test with `act`, cheap on this machine: use a small package (`bitwig-agent` or `toneboosters-archive`). Never
  build AudioGridder, MuScriptor or torch here; read the dry run first. Push, pull request, status and merge are
  replaced by stubs in the local run: a fake `gh` and a local bare repository as remote. No real token, no real pull
  request. Cases: no update; one good update; one broken hash (reverted and named, run red); one good and one broken
  together. Stop the containers of act afterwards.
- A version that only changes `version.json` by a worse or older match must not land: the updater never moves a package
  to a lower version. Add a unit test if none exists.

## 3. Research

- GitHub docs: `GITHUB_TOKEN` and triggered workflows; commit statuses API (`POST /repos/{owner}/{repo}/statuses/{sha}`,
  permission `statuses: write`) and whether a commit status with context `check` satisfies a ruleset's required status
  check; ruleset bypass for GitHub Actions on a personal repository. Pick the narrowest way that lets the job merge
  its own verified pull request without weakening the rule for anyone else, and record why.
- `scripts/updater`: how it reports which packages changed (add a machine-readable list if missing, with a test).

## 4. Design

1. Run the updater; collect the changed packages.
2. For each changed package: `nix build .#<name>` and its `passthru.tests`. On failure: restore its `version.json`
   (and README row) from `HEAD`, record it as failed.
3. If nothing is left: finish; failed packages go to `$GITHUB_STEP_SUMMARY` and the job fails (red run, nothing on
   main) only if a package failed.
4. Else: commit, push `chore/update-packages`, open the pull request (body lists updated and failed packages), mark
   it verified the way the research chose (commit status `check` = success with a link to the run, or the bypass),
   squash-merge it with `gh pr merge --squash --delete-branch`.
5. The run is red if any package failed (so it is visible), green otherwise.

Packages that CI cannot build (requireFile, size; see `ci.nix`) are never updated by the job.

## 5. Files to touch

- `.github/workflows/update.yml` (job `update`, its permissions)
- `scripts/updater/index.py`, `scripts/updater/test_index.py` (changed-package list, if needed)
- `AGENTS.md` "Repository rules": one line on how updates land
- This plan (progress log, then `docs/exec-plans/completed/`)

## 6. Steps

1. Research; decision with sources in the progress log.
2. Updater output and tests: `python3 -m unittest discover -s scripts/updater` green.
3. Job change. Run it locally with `act -j update --eventpath <dispatch event>` against a scratch fork setting or with
   the push and merge steps stubbed by an input; describe exactly what ran. Outcome noted.
4. Merge origin/main, commit, push. No pull request.

## 7. Verification

- Unit tests green; `act` run of the job green with a forced version bump of one package (e.g. set its version back
  locally) and red with a forced broken hash, with the broken package reverted and named.
- After merge: the next scheduled run either does nothing (no updates) or ends with a merged "chore: update packages
  (#N)" commit.

## 8. Risks and rollback

A job that merges by itself: limited to versions that built with their tests in the same run. Rollback: revert the job
to opening a pull request only.

## 9. Progress log

- 2026-12-31: plan written by the orchestrator. Merge after the four music branches and `feat/renovate`.

## 10. Open questions

None.
