# bitwig-agent: build and test independent of the build user

Agent profile: claude-haiku
Status: review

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
- 2026-12-31: Research (source v0.10.3, store path of `.#bitwig-agent.src`). The `<user>` replacement is
  `scripts/native/transcript.py` `scrubber()`, called from `scripts/native/scenario.py` `write_transcript()` with
  `harness.account().pw_name`; `harness.account()` is `pwd.getpwuid(os.getuid())`. No environment variable is read,
  so option B (environment) is not possible without patching the source. Decision: A, `disabledTests` with the
  reason as a comment in `pkgs/bitwig-agent/default.nix`.
- 2026-12-31: Reproduced outside the build: `unshare -r` (uid 0 in a user namespace, name `root`) fails the test at
  `tests/test_native_harness.py:1753` (key `root` in params and result scrubbed to `<user>`); uid 1000 (`lunitrixx`)
  passes it. Dev shell with the test dependencies: `nix develop --impure --file <scratchpad>/devshell.nix`.
- 2026-12-31: Change: `disabledTests` with the reason as a comment in `pkgs/bitwig-agent/default.nix` (option A).
  The test is left out in every build, including the build-user builds where it passed; the redaction itself stays
  covered by `tests/test_transcripts.py`, which passes the user name explicitly.
- 2026-12-31: Step 2, as the normal user (uid 1000, Nix builds as build users): `nix build .#bitwig-agent -L` exit 0,
  pytest `4903 passed, 34 skipped, 9 deselected`.
- 2026-12-31: Step 3, root case: the full suite as uid 0 in a user namespace (`unshare -r`, name `root`), with the
  build's flags (`--ignore-glob` for the two packaging tests, `-k "not (<test>)"`, installed package from the build
  output on the path): `4903 passed, 34 skipped, 9 deselected`. Without the change the same test fails there (see above).
  The root run cannot be a Nix build, because the sandbox always runs as a build user; this is the closest local proof.
- 2026-12-31: Other checks, all exit 0: `nix flake check --print-build-logs` (all checks passed, the smoke test
  included); the NUR evaluation of the workflow (`nix-env -qa` with `restrict-eval`); `nix-build ci.nix`;
  `nix run .#formatter.x86_64-linux -- --check pkgs/bitwig-agent/default.nix`.
- 2026-12-31: `act` is not installed on the worker machine, so `act -j check` was not run; the orchestrator runs it
  after the push. No reviewer agent ran: no `reviewer` agent is among the tools of this worker.
- 2026-12-31: No changelog fragment: the repository has no `changelog.d/` directory.

## 10. Open questions

None.
