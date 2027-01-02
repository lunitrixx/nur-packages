# Add nats-server

Agent profile: claude-haiku
Status: review

## 1. Goal and non-goals

Owner, 2027-01-02 (spelling corrected): "Die Pakete müssen alle eine version.json haben, also an das neue Repo angepasst werden. Jedes Paket
eigener Branch und PR.", "Du musst sehen, wie die alten Pakete gebaut sind, und das dann auf das NUR-Repo umbauen." and "Bitte auch lokal
testen, ob die starten."

Goal: `nats-server` exists here in the form of this repository, does what the old package does, stays current through `scripts/updater`, and is
proven to start in a native NixOS container.

Non-goals: other packages, NixOS modules, a change of `scripts/`. If the updater lacks something, write it into section 10 and stop.
No push and no pull request: the orchestrator does both after its review.

## 2. Current state (2027-01-02)

- The old package is in `.old-package/` of this worktree (untracked, never commit it and never name its origin): the recipe, its history
  `history.txt`, its tests (`smoke-tests.nix`, search for `nats-server`), its update source (`upstreams.toml`) and its rules (`PACKAGING.md`).
- Patterns here: `pkgs/php85` (build of nixpkgs, called with our version), `pkgs/bitwig-studio6` (vendor binary), `lib/start-test.nix`.
- Use the nixpkgs recipe if possible.

## 3. Research

Read first, completely: the old recipe with its history, `docs/PACKAGING.md`, and the recipe of the same program in the nixpkgs of
`flake.lock`, if there is one. Then fill this table. A deviation without evidence is not carried over.

| Deviation of the old package from nixpkgs or from the vendor build | Still needed | Evidence |
| :--- | :--- | :--- |
| Version 2.15.1, source hash of that tag and vendorHash of 2.15.1 | No. Moved to `version.json` as 2.15.4, the newest release | `gh api repos/nats-io/nats-server/releases/latest`: v2.15.4, not a pre-release (2026-12-15). `nix store prefetch-file --unpack` of the tag archive: `sha256-SU1q...`, the same as the locked nixpkgs source. Locked nixpkgs (`0a961f2`) has 2.15.4 with vendorHash `sha256-yqMa...`. |
| Comment of the old file and the hold in its `upstreams.toml`: the pin to 2.15.1 serves a consumer outside this repository | No. Section 4 says the newest release is used | Old `package.nix` header and `upstreams.toml` (`hold`). No file of this repository names the consumer. |
| `maintainers = with lib.maintainers; [ swdunlop derekcollison ]` | No: `maintainers = [ ];` explicit | `docs/PACKAGING.md`, Meta. `redis` and `crowdsec` do the same. |
| `passthru.tests.nats = nixosTests.nats` | Yes, carried over | Same in the old package and in locked nixpkgs (`nixos/tests/nats.nix`, a VM test of `services.nats`). Caveat: the test runs `pkgs.nats-server` of nixpkgs. While nixpkgs has this version the output path is the same (`outPath` of `.#nats-server` equals that of nixpkgs, both `ln0lyhrf...`), so the test runs this build. |
| `doCheck = false`, no unit suite | Yes, as in nixpkgs and the old package | `pkgs/by-name/na/nats-server/package.nix` of the locked nixpkgs. No upstream test is added: nothing in the old package or in nixpkgs runs one. |
| Binaries: the old build has `bin/nats-server` only; the new build the same entry | Yes, no difference in files | Both outputs built locally: `find` lists `./bin/nats-server` in each. Binaries differ in version only (`nats-server: v2.15.1` and `v2.15.4`). |
| Vendor release build: `CGO_ENABLED=0` and `-w` (`.goreleaser.yml`, `docker/Dockerfile.nightly` at v2.15.4). nixpkgs and the old package build with cgo at its default; the binary is dynamically linked against glibc (`file`) | Not changed here: the recipe of nixpkgs and the old package is kept. Open as a note in the log, not a blocker | `.goreleaser.yml` and `docker/Dockerfile.nightly` at tag `v2.15.4`; `pkgs/build-support/go/module.nix` (CGO default); `file` of the built binary. |
| Vendor ldflags `server.serverVersion` and `server.gitCommit` (`-X`). Neither nixpkgs nor the old package sets them | Not carried over. `nats-server --version` prints `v2.15.4` from the `VERSION` constant. The commit stays empty, because the tarball has no VCS data | `server/const.go` at `v2.15.4` (`VERSION = "2.15.4"`, `gitCommit` from build info); the output of the built binary. |
| `meta`: description, homepage, changelog, `asl20`, `mainProgram` | Yes, taken from nixpkgs through `prev.meta` | Locked nixpkgs `package.nix`; the vendor `LICENSE` is Apache License 2.0. |
| `services.nats` has no `package` option: the module runs `${pkgs.nats-server}/bin/nats-server` (not in the old package, found while writing the start test) | Yes, as a fact that shapes the start test: the container gets this package as `nats-server` through `nixpkgs.overlays`, not through an option | `nixos/modules/services/networking/nats.nix` of the locked nixpkgs, `ExecStart` and `validateConfig`. |
| `passthru.packageType = "modified"` (not in the old package or in nixpkgs) | Yes, new | `scripts/list/extract.nix` reads the field; `redis` and `crowdsec` use `modified` for a nixpkgs recipe with our version. |
| The vendor publishes a Dockerfile (`docker/Dockerfile.nightly`, not in the old package) | Stored unmodified, as `AGENTS.md` asks | `docs/vendor-blueprints/nats-server/2.15.4/` with `SOURCE.md`; `git hash-object` of the file equals the blob id of the vendor repository. |

Rejected alternative: copying a recipe of nixpkgs. A build that nixpkgs has is called, with our version and our deviations only.
Rejected alternative for the start test: `services.nats` overridden through `systemd.services.nats.serviceConfig.ExecStart` with `mkForce`. It
copies the module's internal config path, so the unit would break with every change of the module.

## 4. Design

- `pkgs/nats-server/version.json` holds every version and hash; the Nix code holds none.
- The version is the newest one the updater finds, not the one of the old package.
- The attribute names and the outputs stay as they were, so users only change the input.
- What another package here needs too stands once in `lib/`.
- Start test (`passthru.startTest`): `services.nats` with the package, port 4222, publish and subscribe once.
- Comments are short and say why.

## 5. Files to touch

- `pkgs/nats-server/` (new), `default.nix`, `overlays/default.nix` (alphabetical), a file in `lib/` only if section 2 names it
- `README.md` (only through `scripts/list/index.py`), this plan

## 6. Steps

1. Fill the table of section 3.
2. Write the package and register it. Done when it builds.
3. Carry over the old tests as `passthru.tests`. Done when each builds.
4. Write the start test and run `scripts/start/index.py nats-server`. Done when it prints `ok`. Then break it once on purpose, for example with a wrong
   port, and see it fail.
5. Regenerate the README list, run section 7, enter the results in the progress log, commit, set the status to `review`. Stop there.

## 7. Verification

- `nix build .#nats-server` and every test: succeed.
- `scripts/start/index.py nats-server`: `ok`.
- `python3 scripts/updater/index.py --check nats-server`: the version is current.
- The programs in `bin/` and the files in `share/` and `lib/systemd` are those of the old package; each difference has a reason in the progress log.
- `nix flake check`: succeeds. `git diff main --stat` shows only the files of section 5.

## 8. Risks and rollback

- Long builds run once, in the foreground, never two at the same time.
- This repository is public: no company, customer, host, address or workstation path in any file or commit.
- Rollback: revert the pull request; nothing uses the package yet.

## 9. Progress log

- 2027-01-02: plan written.
- 2027-01-02: section 3 filled. Newest release is v2.15.4 (`gh api repos/nats-io/nats-server/releases/latest`). The locked nixpkgs
  has 2.15.4 as well, and its `outPath` equals the one of `.#nats-server` (both `ln0lyhrf...`), so the build is nixpkgs' own output.
- 2027-01-02: `pkgs/nats-server/`: the nixpkgs recipe is called by path; `version`, `src` (`fetchFromGitHub`, tag `v<version>`) and
  `vendorHash` (`dependencyHashes.goModules`) come from `version.json`. `packageType = "modified"`, `maintainers = [ ]`, `meta` and
  `passthru` are kept from the recipe with `prev`. Registered in `overlays/default.nix` and `default.nix`. README regenerated with
  `scripts/list/index.py` (row `nats-server | modified | 2.15.4 | High-Performance server for NATS | Apache-2.0`).
- 2027-01-02: vendor blueprint: `docker/Dockerfile.nightly` of `v2.15.4`, stored unmodified in
  `docs/vendor-blueprints/nats-server/2.15.4/` with `SOURCE.md`. The git blob id of the file equals the one of the vendor repository.
- 2027-01-02: `nix build .#nats-server`: succeeds. `bin/` has `nats-server` only, the same entry as the old package. Both built here:
  the old one from the untracked copy (`nats-server: v2.15.1`), the new one (`nats-server: v2.15.4`). Binaries differ by version only.
- 2027-01-02: difference kept, not changed: the vendor release build sets `CGO_ENABLED=0` (`.goreleaser.yml` and the Dockerfile of
  the tag). nixpkgs and the old package build with cgo at its default, and the binary is dynamically linked against glibc. The recipe
  of nixpkgs and the old package is kept; the owner may decide to follow the vendor. Not a blocker.
- 2027-01-02: start test. `services.nats` has no `package` option and runs `pkgs.nats-server` (found in the module, section 3). The
  container therefore gets this package under that name through `nixpkgs.overlays`. Check: the NATS unit and port 4222, then one
  message published and received with natscli (a second once a second until the subscriber has written it). Local run of the built
  server on a second port with natscli: the received file has the line `hello`, which is what the check greps for.
- 2027-01-02: `python3 scripts/start/index.py nats-server`: `nats-server: ok (41 s)`, exit 0.
- 2027-01-02: broken on purpose: `ports = [ 4223 ]`. `nats-server: failed`, "nothing listens on port 4223 inside the container after
  60 s", exit 1. The port is back at 4222 (the file is the one of the passing run).
- 2027-01-02: updater. `python3 scripts/updater/index.py --check nats-server`: "2.15.4 is current". A forced run from a temporary
  `2.15.3` in `version.json` gave the same `version.json` byte for byte (`source.hash` and `goModules` recomputed), so the updater
  reads this package's hashes the way the committed file has them.
- 2027-01-02: `passthru.tests.nats` (`nixosTests.nats`, the NixOS test of nixpkgs): `nix build .#checks.x86_64-linux.nats-server-nats`
  substituted the result from the cache; `nix build --rebuild` of the same check then ran again and compared the outputs: exit 0. The
  VM images came from the cache, the test itself ran here.
- 2027-01-02: `nix fmt`: 0 files changed. `nix flake check`: "all checks passed!", exit 0 (x86_64-linux; aarch64-linux is not checked
  by the default, as before).
- 2027-01-02: no changelog fragment is kept by this repository, so none is added.
- 2027-01-02: reviewer: no reviewer subagent is among this agent's tools, so none ran.
- 2027-01-02: the steps of section 6 are done. The plan is moved to `docs/exec-plans/completed/` with the status `review`.

## 10. Open questions

None.
