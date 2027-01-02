# Start every package in a native NixOS container

Agent profile: claude-haiku
Status: done

## 1. Goal and non-goals

Owner, 2027-01-02 (spelling corrected): "Bitte auch lokal testen, ob die starten. Weil ein flake check sagt ja nur, dass der Bau erfolgreich
war. [...] Am besten schreibst du dafür auch ein Helper-Script, das einen eigenen NixOS-Container dafür erstellt, nativ natürlich. Damit unser
System nicht zugemüllt wird."

Goal: one command starts a package of this repository in its own native NixOS container and says whether it really runs:

```sh
scripts/start/index.py php85            # one package
scripts/start/index.py php85 redis      # several, one after the other
scripts/start/index.py --all            # every package that has a start test
scripts/start/index.py --list           # packages with and without a start test
```

About 40 packages follow. Each of them describes its start test in a few lines; everything common stands once in `lib/start-test.nix`.

Non-goals: start tests for other packages than the two of step 3, a workflow change, end-to-end tests of whole services.
No push and no pull request: the orchestrator does both after its review.

## 2. Current state (2027-01-02)

- `passthru.tests` of each package becomes a check of `nix flake check`. These tests run a program once, mostly with `--version`.
- The workstation has KVM and the Nix features `kvm` and `nixos-test`, but not `uid-range` and `auto-allocate-uids`. The `containers` option of the NixOS
  test framework needs those two, so it does not work there without a change of the system.
- The user has no root rights for tests. `nixos-container` and `systemd-nspawn` on the host would need them and would leave state in `/var/lib`.

## 3. Research

Read in the nixpkgs of `flake.lock`: `nixos/modules/virtualisation/nixos-containers.nix`, `nixos/tests/containers-ephemeral.nix`,
`nixos/tests/containers-portforward.nix`, `nixos/lib/testing/`, and the manual chapter on NixOS tests.

Rejected alternatives:

- A container directly on the host: needs root and leaves state.
- The `containers` option of the test framework: needs a change of the host's Nix settings. It is faster, so `lib/start-test.nix` hides the
  choice, and a later change touches only that file.
- Docker or Podman: not allowed in this repository's tests; only native containers.

## 4. Design

`lib/start-test.nix` is a function that returns a NixOS test. The test has one small virtual machine, and in it one declarative container
`containers.app` with `ephemeral = true` and `privateNetwork = true`. The package runs inside the container. Everything happens in the Nix
build sandbox: no root, no network, and nothing is left on the host except store paths, which the garbage collection removes.

A package describes its test in `passthru.startTest`. It is not part of `passthru.tests`, because `nix flake check` would then start a machine for
every package on every run. Arguments:

| Argument | Meaning |
| :--- | :--- |
| `name` | name of the package |
| `config` | NixOS configuration of the container, for example `services.redis.servers.main` with the package |
| `units` | systemd units that must be active, and still be active without a restart after ten seconds |
| `ports` | TCP ports that must answer inside the container |
| `script` | further commands that must succeed inside the container, for example an HTTP request with its expected answer |
| `graphical` | starts a virtual X server in the container, runs the program as a normal user, and waits until a window with the given title exists |
| `memory`, `diskSize` | size of the virtual machine; small defaults |

A test with neither units, ports, script nor graphical is an error: it would prove nothing.

`scripts/start/index.py` (Python standard library):

- builds `.#packages.<system>.<name>.startTest` with `--no-link`, one at a time, guarded by a lock file in the user's runtime directory, so that parallel
  worktrees do not start many machines at once;
- prints one line per package, `ok`, `failed` or `no start test`, with the time it took, and for a failed one the last lines of the log;
- exits with 1 if one failed or a named package has no start test;
- `--rebuild` repeats a test that already passed.

## 5. Files to touch

- `lib/start-test.nix`, `scripts/start/index.py`, `scripts/start/test_index.py` (new)
- `flake.nix` (the unit tests of `scripts/start` in `scripts-unit-tests`)
- `pkgs/audiogridder/default.nix`, `pkgs/muscriptor/default.nix` (their `startTest`)
- `docs/PACKAGING.md` (section Tests), `AGENTS.md` (one line), this plan

## 6. Steps

1. `lib/start-test.nix` with a service from nixpkgs as a first try, outside the repository's files. Done when a correct one passes, and each of these fails
   with a clear message: a unit that exits at once, a unit that restarts again and again, a port nobody listens on, an empty test.
2. `scripts/start/index.py`, tests first. Done when the unit tests pass.
3. Start tests of `audiogridder` (its server, graphical) and `muscriptor` (its web server answers; no model is downloaded). If muscriptor cannot start
   without a model, test the clearest state it reaches and write that down. Done when `scripts/start/index.py audiogridder muscriptor` prints `ok` twice.
4. Documentation: every new package has a `startTest`, or its plan says why it cannot have one. Run section 7, enter the results in the progress
   log, commit, and set the status to `review`. Stop there.

## 7. Verification

- The four wrong cases of step 1 fail, the right one passes; commands and messages stand in the progress log.
- `scripts/start/index.py --all`: `ok` for both packages, and the time of each.
- `nix flake check` succeeds and does not build a start test.
- After a run, `machinectl list` and `ls /var/lib/nixos-containers` on the host show nothing new, and no `result` link exists.
- `git diff main --stat` shows only the files of section 5.

## 8. Risks and rollback

- Memory: a virtual machine runs in the Nix daemon, not in the agent. Run one at a time; the lock enforces it.
- Programs for a graphics card cannot be started fully. Their packages test as far as a machine without one allows.
- Rollback: revert the pull request; the build of the packages does not depend on it.

## 9. Progress log

- 2027-01-02: plan written.
- 2027-01-02, step 1 (verified, nixpkgs 0a961f2, redis-main as the service): `tests/start-test/cases.nix`, each case a VM
  run on this machine.
  - `ok` (redis, port 6379, ping): passes, `vm-test-run-start-redis-ok` builds, 28 s.
  - `exits` (unit `false`): `Exception: unit exits failed in the container`, with the journal of the unit.
  - `restarts` (`true`, Restart=always, no start limit): `unit restarts is not stable: ... NRestarts 17 became 25 within
    ten seconds`.
  - `noport` (redis, port 6380 nobody listens on): `Exception: nothing listens on port 6380 inside the container after 60 s`.
  - `empty` (no units, ports or script): eval error `start test empty checks nothing: give units, ports or script`.
  - Two things found on the way, both of the test config and not the framework: a named redis server defaults to port 0
    (no TCP), and `callPackage` fills a missing argument `units` from `pkgs.units`, so `lib/start-test.nix` reads its
    options from the argument set.
- 2027-01-02, step 2: `scripts/start/index.py` and `test_index.py` (18 unit tests, run by `scripts-unit-tests` in the flake).
  Not verified by a real start run against a package in the script itself; `muscriptor` below went through the script.
- 2027-01-02, step 3, muscriptor: `python3 scripts/start/index.py muscriptor` gave `muscriptor: ok (38 s)`.
  The serve check was refactored to share the tiny model (`pkgs/muscriptor/tiny-model.py`, `tiny-model.nix`) with the start
  test, which is a file beyond section 5 of this plan. `nix build .#muscriptor.tests.serve` passes.
- 2027-01-02, step 3, audiogridder: NOT RUN. The orchestrator ordered no more VM runs on this machine (systemd-oomd
  kills agents during VM runs). The test is written (`pkgs/audiogridder/default.nix`, `passthru.startTest`, units `xvfb`
  and `audiogridder-server`, port 55056, `graphical = true`). Its state is open, see Open questions.
- Deviation from section 4: the `graphical` option starts the virtual X server and a normal user `tester`, but checks no
  window. The server's window `AudioGridderServer` (SplashWindow, `Server.cpp:1170` hides it after the plugin list is
  loaded) exists only while the server starts, so a window check after the units were stable would usually find nothing.
- Not run: `nix flake check` (it starts the existing VM tests, which the orchestrator forbade), `--all`, `audiogridder`.
  Run by me: `scripts-unit-tests`, `formatting`, `readme-current` checks (no VM).
- 2027-01-02, review by the orchestrator (VM runs on its side, not mine): the five cases behave as above, with a different
  number in the `restarts` message (`NRestarts 14 became 22`); `audiogridder: ok (45 s)`; `muscriptor: ok`; `--all` ok;
  `nix flake check` exit 0; no leftovers on the host.
- 2027-01-02, fix from the review: the default `pkgs` of `tests/start-test/cases.nix` is now the nixpkgs input of the flake,
  not its `legacyPackages` (which hold only this repository's packages and have no `callPackage`). Checked by evaluation
  only: `ok.drvPath` evaluates, `empty` fails with `checks nothing`.
- Step 4 (docs): `docs/PACKAGING.md` section Tests, `AGENTS.md` one line, `flake.nix` unit-test line done.

- 2027-01-02, status set to done; the plan moved to `docs/exec-plans/completed/`. Rebased on origin/main, no conflicts.

## 10. Open questions

- Does `audiogridder` pass its start test? Answered by the orchestrator's review: `audiogridder: ok (45 s)`.
- Is a `graphical` option without a window check acceptable? Decided by default, not by the owner: no window check for now,
  because the window exists only during start. Units and the port carry the check; a window check can be added later if
  a reliable signal appears.
