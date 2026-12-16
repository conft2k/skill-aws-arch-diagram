# 03: The summary's hint-search redraws

**Status:** ready-for-human (2026-12-16): the user's call, because it changes the printed hints, not drawings

- **What it costs.** After choosing the drawing, the summary checks fix hints by drawing again:
  - up to 6 `render_readable` per F4
  - up to 4 `draw_final` per LINE OVER TEXT that can be searched (`line_over_text_tip`, layout.py:1424; also 1260-1288, 1304, 1440-1445)
  - beyond the 12/16 candidate budget, while F6 remains (2751-2754)
- **Cloud WAN.** 8.7 s of a 14.6 s run, for one hint whose answer was "no value: none of the 2 nearest changes clears it".
- **Corpus.** 43 s (4%), 40.5 s of it in 9 runs.
- **Options.**
  - Skip the search on intermediate runs and run it on request with a flag.
  - Cap it by time.
  - Run it only when the warning is the last problem left.
- **Effect.** Drawings stay the same; `try:` lines and the guidance that reads them change, so it is MINOR.
