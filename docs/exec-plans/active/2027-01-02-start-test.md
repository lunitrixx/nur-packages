# Start every package in a native NixOS container

Agent profile: claude-haiku
Status: running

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

## 10. Open questions

None.
