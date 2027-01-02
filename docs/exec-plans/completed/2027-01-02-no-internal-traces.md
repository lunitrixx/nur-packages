# Remove internal traces from the completed plans

Agent profile: claude-haiku
Status: review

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

Search on the branch before the change: `git grep -n -I -i -E` with the word list of section 1 (the list is not stored here), plus
absolute paths under `/home` and `~/`. Line numbers are those before the change. Hits (7 files, 56 lines changed in total):

- `2026-12-31-audiogridder.md`: title (1), owner quote (8), non-goals (22), source path of the package (27), source repository and
  checkout path (35, 36), overlay name (56), upstreams entry (61), comparison lines (19, 102, 112). Replaced by "the old package repository"
  and repository-relative paths; the checkout path is replaced by "checked out locally (path not recorded)".
- `2026-12-31-bitwig-studio6.md`: title (1), owner quote (8), non-goals (22), source path (27), source repository and checkout path (35, 36),
  overlay name (56), upstreams entry (61), comparison lines (19, 102, 114), build-logic source (132). Same replacements.
- `2026-12-31-serum2.md`: title (1), owner quote (8), non-goals (22), source path (27), source repository and checkout path (35, 36),
  overlay name (56), upstreams entry (61), comparison lines (19, 102, 112, 126, 167, 170, 173). Same replacements.
- `2026-12-31-toneboosters-archive.md`: title (1), owner quote (8), non-goals (22), source lines (27, 35), overlay name (56), upstreams
  entry (61), comparison lines (19, 87, 97, 110, 120, 121, 123, 129, 155). Same replacements; the private-host wording stays generic.
- `2026-12-31-cachix.md`: a private host name in the non-goals (23) becomes "a private host"; the licence line (117) names the old package repository.
- `2026-12-31-renovate.md`: line 28 names the company repositories and an example path; becomes "the owner's other repositories" and
  "the old package repository's renovate.json".
- `2026-12-31-skeleton-and-muscriptor.md`: line 115 quoted the search command with its words; now "a search with the orchestrator's word
  list (not stored here)". Line 137 had a home-directory cache path; now "the user cache directory of muscriptor".

Not changed, on purpose: `lunitrixx/nur-packages` and `lunitrixx/nix-config` are public GitHub names, not paths under `/home`
(see open questions). `modules/home/...` is a repository-relative module path. No hit in `README.md`, `AGENTS.md`, `docs/` outside the
plans, `.github/`, `scripts/` or any `pkgs/*` file.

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
- 2027-01-02, agent (claude-haiku): the start message carried no word list. Searched without it first, replaced the hits found by
  their host, organisation and path markers, then the owner's word list arrived mid-turn. Searched with it: hits listed in section 3,
  replaced as described there. A second pass found and replaced the last hits (a private host name, a home-directory cache path,
  a search command quoting the words).
- 2027-01-02: verification. Search with the word list on the branch: no hit except `modules/home/...` and `lunitrixx/...` (not
  `/home` paths). `nix flake check --no-build`: "all checks passed!" (aarch64-linux omitted, as before). No VM runs.
- 2027-01-02: step 4 done. Plan moved to `completed/` with status `review`.

## 10. Open questions

- For the owner: `lunitrixx/nix-config` stays in seven plans (as the owner's own public configuration repository name; not a path under
  `/home`, not a company name). If it should go too, it is the same one-line replacement in each file: say so and it is done. Not blocking.
