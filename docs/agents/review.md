# Reviewing a change to the skill

A change can pass every test and still make the drawings worse for their reader. The
code review checks that the engine does what the guidance says. Two more reviews check
the guidance itself and the drawings it produces. All three run with Codex as an
independent reviewer, and none of them sees the author's conclusions.

## 1. Code review

Scope: `scripts/` and `tests/`. Does the engine do what `SKILL.md` and `references/` say?
Can a spec the engine passes still break a rule? Run it with
`~/.claude/scripts/codex-review.sh`.

## 2. Guidance review against the purpose

Run this whenever `SKILL.md`, `references/` or a template changes. Give the reviewer
`SKILL.md`, "What the diagram is for, and when it is done", and the diff, and ask:

- Does any rule, recipe or check make a drawing lose content or story to satisfy a
  visual rule or an engine limit? For example: splitting what the request wants on one
  page, dropping an element, shortening a path, or turning a concept into a line label.
- Does a pattern's recipe draw everything that pattern's "What the drawing must show"
  list names?
- Do two places in the guidance contradict each other?

## 3. Cold reader test of the drawings

Run this whenever a change alters a worked example, a template or a held-out run's
deliverable. Attach the PNGs with `codex exec -i <png> ...` and use the prompt in
`docs/agents/reader-test-prompt.md`. The reviewer first describes the design from the
pictures alone, then compares that with the request text and lists what a reader would
get wrong or miss. The prompt also asks how many pictures the reader needs and whether
the request asked for one.

A finding at critical or major is a level 1 or 2 defect (`SKILL.md`). It blocks the
release in the same way a failing test does. Fix the guidance or the engine that
produced it, not only the one drawing.

Judge each finding against the reader's own first-step account, not by its label alone.
A finding blocks only when that account gets the design wrong or leaves out something
the request needs: a component, a boundary, a hop, a direction, or the intent. When the
account is right and the finding asks for another way of showing the same thing, it is
at most minor. Each run of the test tends to find something new to ask for, so without
this rule the fixes never end and the drawing grows. Record the judgment and the account
it rests on in the ticket that tracks the release.
