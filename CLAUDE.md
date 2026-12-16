# skill-aws-arch-diagram

## Agent skills

### Issue tracker

Local markdown under `docs/dev/<feature>/` (spec.md + tickets/NN-<slug>.md), committed. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default roles (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix) as `Status:` lines. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

## Versioning

The skill is versioned with SemVer. One value, kept in three places that `tests/test_version.py` checks against each other:
- `SKILL.md` frontmatter `metadata.version`
- the newest `## [X.Y.Z] - YYYY-MM-DD` entry in `CHANGELOG.md`, with its link line at the bottom
- a `vX.Y.Z` tag on the release commit

**Bump:**
- MAJOR: a spec that drew before no longer draws the same way on purpose (a key removed or redefined, an output format changed).
- MINOR: specs still load, but drawings or guidance change (a routing or placement rule, a spec key, a template, a rule in SKILL.md or `references/`).
- PATCH: fixes that keep what a drawing means, wording, tests and corpus.
- Changes under `docs/dev/` alone, or under `tests/` alone, need no release.

**Release:** in the commit that lands the change on main:
1. Raise `metadata.version`.
2. Add the CHANGELOG entry: what changes in the drawings, what changes in the guidance, what is left (ticket paths).
3. Run `tests/test_version.py` with the rest.
4. Tag that commit `git tag -a vX.Y.Z -m "vX.Y.Z"`. Push the tag only when the user asks for a push.
