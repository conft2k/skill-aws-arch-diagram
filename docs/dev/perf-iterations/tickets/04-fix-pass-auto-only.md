# 04: `fix_pass` plans only auto fixes

**Status:** wontfix until proven (2026-12-16)

- **Change tried.** Outside selection, `fix_pass` (layout.py:675) calls `adv.plan()`, which also works out position hints that have no auto fix and are dropped. The trial called `plan(auto_only=True)` every time.
- **Corpus result.**
  - 0 changed drafts, 0 worse, check and rule deltas 0
  - wall time 0.908× (140.6 s → about 128 s)
- **Why not shipped.** In the full plan, `pick` puts an element in `settled` (check_layout.py:1697). A later problem on the same element then takes that hint in place of its own auto fix, such as SMALL TEXT (line 2044). With `auto_only` that auto fix applies, so a drawing can change even though none did in the corpus. Shipping it needs that proof or a MINOR decision.
