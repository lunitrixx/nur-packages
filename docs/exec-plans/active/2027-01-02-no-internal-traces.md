# Remove internal traces from the completed plans

Agent profile: claude-haiku
Status: running

## 1. Goal and non-goals

Owner, 2027-01-02: this public repository holds no trace of the company: no company or host name, customer, address or workstation path, in
no file (master plan rule 2 of the platform consolidation; asked and answered in the room: remove it).

Goal: a search with the orchestrator's word list (sent to the agent with the start message, never stored in this repository) finds nothing that names a company host, organisation, or a path of one
workstation. The plans keep their meaning: "the old package repository at revision <rev>" instead of the host and path.

Non-goals: rewriting Git history (it stays, the owner accepted that); changes of code, packages or workflows.

## 2. Current state (2027-01-02)

Seven completed plans under `docs/exec-plans/completed/2026-12-31-*.md` name the company Git host, the old organisation and a workstation path
(audiogridder, bitwig-studio6, cachix, renovate, serum2, skeleton-and-muscriptor, toneboosters-archive). Also check `README.md`, `AGENTS.md`,
`docs/`, `.github/`, `scripts/` and every `pkgs/*` comment with the same search.

## 3. Research

Run the search of section 1 (word list from the start message) and list every hit with its file and line in this section, with the replacement.

## 4. Design

- Replace host and organisation with "the old package repository" and keep revisions (`952b6c9`) where they carry information.
- Replace workstation paths with a repository-relative description or drop them.
- Add a check that keeps it so, if the repository has a place for such checks (for example a `git grep` in the flake checks or a hook): the
  word list must not itself name the company in the public repository, so use a pattern that the check reads from an environment variable or
  a file outside the repository, or skip the check and say why.

## 5. Files to touch

- The seven plans and any other hit of section 3, this plan; a check only if section 4 allows it.

## 6. Steps

1. Fill section 3.
2. Replace.
3. Run the search again: no hit. `nix flake check --no-build`.
4. Progress log, status `review`, move this plan to `completed/`, commit. Stop: no push, no pull request. No VM runs.

## 7. Verification

- The search of section 1 on the branch finds nothing; this plan itself names no host and holds no word list.
- `nix flake check --no-build` passes.

## 8. Risks and rollback

- None. Rollback: revert the pull request.

## 9. Progress log

- 2027-01-02: plan written by the orchestrator.

## 10. Open questions

None.
