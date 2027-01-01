# Scheduled package updates: build first, merge only when green

Agent profile: claude-haiku
Status: review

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
- 2027-01-01, research: `gh api repos/lunitrixx/nur-packages/rulesets/30992371` (read only). `protect-main` is active on
  the default branch, requires the status check `check` with `integration_id` 15368 (GitHub Actions), has no bypass
  actors, allows squash only, requires 0 approvals and a strict (up to date) branch.
- 2027-01-01, decision: the job starts `check.yml` on `chore/update-packages` with `gh workflow run check.yml --ref`,
  watches that run and squash-merges only when it succeeds. Sources: GitHub docs, "Triggering a workflow"
  (https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow): events
  triggered by GITHUB_TOKEN do not start workflows, except `workflow_dispatch` and `repository_dispatch`; a pull request
  opened by GITHUB_TOKEN starts its `pull_request` runs only after a person approves them (same page). So the check of
  `check.yml` is the real required check, from the GitHub Actions app the ruleset pins.
- Rejected: (a) a commit status `check` posted by the job: with a pinned integration, a commit status from another
  source blocks the merge (GitHub changelog, December 1, 2021,
  https://github.blog/changelog/2021-11-30-ensure-required-status-checks-provided-by-the-intended-app/); (b) a check run
  created by the job with GITHUB_TOKEN: the troubleshooting page says such runs can stay "Expected" and recommends another
  approach (https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks);
  (c) a GitHub App token: a new App and a new secret, an owner decision that is not needed here; (d) removing the pin or
  adding a bypass actor: weakens `protect-main` for everyone; (e) a direct push: the ruleset requires a pull request.
- 2027-01-01, Cachix (answers the point in 2a): the dispatched `check.yml` run pushes the free closure, because its push
  step runs for every event that is not a `pull_request`. The update job adds no push step and no secret, so verified
  packages reach the cache before they are merged.
- 2027-01-01, implementation: `scripts/updater/index.py` refuses to move a package to a version that is not newer
  (`version_key`, `is_newer`; numbers first, a suffix sorts below the bare number), keeps going after a failing package
  and names it in the job summary (`append_summary`). New `scripts/updater/verify.py`: builds every changed package and
  each `passthru.tests` attribute with `nix build`, refuses packages that need a manual download, restores a failing
  package's `version.json` from HEAD and regenerates the README. The changed list comes from `git diff` against HEAD, so
  the updater output format did not change. `.github/workflows/update.yml`: the job described in section 4, with
  `contents`, `pull-requests` and `actions` write; `concurrency` keeps two runs apart. `AGENTS.md`: one line on how
  updates land. Reused: `scripts/list/index.py` for the README, the `check.yml` action pins and cache step.
- 2027-01-01, defects the local runs found and that are fixed: (1) a README that differs from the generated table alone
  opened and merged a pull request; the condition now looks at `pkgs` only. (2) The "Updated" section of the pull request
  body was empty, because the names were read from the index after the commit; they are read from `HEAD~1..HEAD` now.
- 2027-01-01, local checks: unit tests `python3 -m unittest discover -s scripts/updater -p 'test_*.py'`: 49 tests OK.
  `nix build` of `checks.x86_64-linux.{formatting,readme-current,scripts-unit-tests,ci-free-only}`: exit 0.
  `nix flake check --no-build`: all checks evaluate. NUR evaluation as in `check.yml`: exit 0. `ruff format --check`
  and `actionlint` with `shellcheck` on both workflows: clean. Not run: `nix flake check` with builds and
  `nix-build-uncached ci.nix`, because they build AudioGridder, MuScriptor and torch, which AGENTS.md keeps off this
  machine. The repository has no changelog fragments, so none was added.
- 2027-01-01, local `act` runs (act 0.2.99 on the Podman socket, the real `update.yml`, job `update`). Stubs only: the
  `gh` CLI (records every call, simulates the pull request, the check run and the merge), the remote (a local bare
  repository, `GITHUB_SERVER_URL` pointed at it), and the three pinned actions, served from local mirrors. The scratch
  repository held only `bitwig-agent` and `toneboosters-archive`; it lived outside this repository. Results:
  - no update: green; no `gh` call; `main` unchanged.
  - one good update (`toneboosters-archive` 2.1.7 to 2.1.8): the package and its smoke test built; the pull request body
    lists the update; the check was dispatched; the merge moved `main`; run green.
  - one broken package (a forced failing test, because the updater computes the hash itself): restored to 2.1.7, named
    in the summary, no pull request, run red, `main` unchanged.
  - one good and one broken (`bitwig-agent` 0.10.2 to 0.10.3, and the broken `toneboosters-archive`): `bitwig-agent`
    merged, `toneboosters-archive` kept on 2.1.7 and named, run red.
  - check red (the stub answers failure): pull request closed with its branch deleted, no merge, `main` unchanged, run red.
  - not run: merge refused. The scratch directory was removed by something outside this job while that run was being
    prepared, and the case was not repeated; the branch is read, not executed.
- 2027-01-01, open after the merge: the stubs assume how GitHub answers `gh run watch`, `gh pr merge` and the required
  check of a dispatched run. The first real run is the check of this plan: run `update.yml` by hand once after the merge
  and read the ruleset history of the merged commit.
- No reviewer subagent is available in this worktree; none ran.

## 10. Open questions

None.
