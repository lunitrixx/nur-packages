# Add nats-server

Agent profile: claude-haiku
Status: running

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

Rejected alternative: copying a recipe of nixpkgs. A build that nixpkgs has is called, with our version and our deviations only.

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

## 10. Open questions

None.
