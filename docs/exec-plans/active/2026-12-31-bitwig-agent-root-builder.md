# bitwig-agent: build and test independent of the build user

Agent profile: claude-haiku
Status: running

## 1. Goal and non-goals

Owner, 2026-12-31: "Ich möchte online keine kaputten CIs sehen. Online sollen die nur rot werden oder grün" (spelling
corrected). The CI job must give the same result locally (act) and on GitHub.

Goal: `bitwig-agent` builds with its tests both when the Nix builder runs as an unprivileged build user (GitHub runner,
multi-user Nix) and when it runs as `root` (single-user Nix inside an act job container). Non-goals: other packages,
the workflow.

## 2. Current state (2026-12-31, measured by the orchestrator)

- Local `act -j check` (catthehacker/ubuntu:act-latest on Podman) fails in "Flake check": `bitwig-agent` 0.10.3 tests
  `1 failed, 4903 passed, 34 skipped, 8 deselected`.
- Failing test: `tests/test_native_harness.py::test_a_scenario_records_every_exchange_and_gives_a_readback_verdict_the_record_commits`
  (assert at line 1753). The recorded exchange has the JSON key `root` (the project key's root note) replaced by
  `<user>`: the harness redacts the current user name from recordings, and in the act container the build runs as user
  `root` (`tmp_path` = `.../pytest-of-root/...`). With a build user such as `nixbld1` the same test passes (it passed in
  the GitHub runs of the same package).
- So the test depends on the build user's name; the package itself is fine.

## 3. Research

Read `tests/test_native_harness.py` around the failing test and the redaction code it exercises in `src/` at tag
v0.10.3 (search for `<user>`). Decide between:

- A: disable only this test in `disabledTests`, with a comment giving the reason (redaction of the user name `root`
  collides with the JSON key `root`).
- B: set the user-name source the redaction reads (for example `USER`/`LOGNAME` or `HOME`, whichever the code uses) to
  a fixed neutral value in `preCheck`, so the test runs everywhere.

Prefer B if the code reads an environment variable that can be set without touching the source; otherwise A. Do not
patch upstream source.

## 4. Design

One change in `pkgs/bitwig-agent/default.nix`, with a comment that states why.

## 5. Files to touch

- `pkgs/bitwig-agent/default.nix`
- This plan (progress log, then `docs/exec-plans/completed/`)

## 6. Steps

1. Research, decision with the code reference in the progress log.
2. Change; `nix build .#bitwig-agent -L` green as the normal (non-root) user.
3. Prove the root case: `nix build .#bitwig-agent --rebuild` cannot run as root here, so instead run the failing test
   from the build's source with the environment the build uses and the user name forced to `root` if the code reads it
   from the environment (B), or show that the test is deselected (A). Record the command and result.
4. Commit, push the branch. Do not open a pull request.

## 7. Verification

- `nix build .#bitwig-agent -L` green; `nix flake check` green.
- The orchestrator runs `act -j check` locally after the push; it must be green.

## 8. Risks and rollback

One test less (A) or a fixed user name in the test environment (B); revert the commit.

## 9. Progress log

- 2026-12-31: plan written by the orchestrator from the local act run.

## 10. Open questions

None.
