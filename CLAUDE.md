# skill-aws-arch-diagram

## Agent skills

### Issue tracker

Local markdown under `docs/dev/<feature>/` (spec.md + tickets/NN-<slug>.md), committed. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default roles (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix) as `Status:` lines. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

### Reviews

A change to the skill gets the reviews in `docs/agents/review.md`. The code review runs on `scripts/` and `tests/`. The guidance review checks `SKILL.md`, `references/` and the templates against the skill's purpose. The cold reader test runs on the PNGs of the examples it changes. A critical or major finding from the reader test blocks the release when the reader's own account of the design is wrong or leaves out what the request needs (the rule in `docs/agents/review.md`).

## Versioning

The skill is versioned with SemVer. One value, kept in three places that `tests/test_version.py` checks against each other:
- `SKILL.md` frontmatter `metadata.version`
- the newest `## [X.Y.Z] - YYYY-MM-DD` entry in `CHANGELOG.md`, with its link line at the bottom
- a `vX.Y.Z` tag on the release commit

**Bump:**
- MAJOR: a spec the previous version accepted now fails to load or means something else (a key removed or redefined, an output format changed).
- MINOR: every such spec still loads and means the same, but drawings or guidance change (a routing or placement rule, a new spec key, a template, a rule in SKILL.md or `references/`).
- PATCH: fixes that keep what a drawing means, wording, tests and corpus.
- Changes under `docs/dev/` alone, or under `tests/` alone, need no release.

**Release:** in the commit that lands the change on main:
1. Raise `metadata.version`.
2. Add the CHANGELOG entry: what changes in the drawings, what changes in the guidance, what is left (ticket paths).
3. Before committing, run `tests/test_version.py` with the rest. This checks the two files; the tag test compares a tag on HEAD with HEAD's committed files, so the previous release's tag does not fail it.
4. Commit, then tag that commit `git tag -a vX.Y.Z -m "vX.Y.Z"`.
5. Confirm `git tag --points-at HEAD` prints `vX.Y.Z`, then run `tests/test_version.py` again: only now does the tag test compare the new tag (with no tag on HEAD it skips).
6. Push the tag only when the user asks for a push.
