# 14: What the compact change (v1.4.0) leaves

**Status:** needs-triage (2026-12-17)

v1.4.0 makes containers compact. Each box's imposed width shows in `--explain`. A column holding unrelated node groups is split into columns of their own, as a judged candidate (`compact_tracks`). Room the feedback rounds added is taken back when the chosen drawing holds without it (`shrink_feedback`). User feedback that led to it: whitespace took too much of the page, and the containers should be compact without hurting legibility. Left:

- **The take-back search does not try middle values.** When giving all the label distance back loses the width gain, no value in between is tried (`layout.py` around line 3236).
- **`tests/whitespace.py` ignores `pad_top`.** `_pads` reads `pad_left`, `pad_right` and `pad_bottom`, but always uses the base pad for the top. So a box with its own `pad_top` is measured against the wrong inner edge (`tests/whitespace.py:_pads`).
- **DNS (ticket 12 spec, run 4) stays below the 10px target.** With the compact engine it draws at 7.95px. Rearranging the columns by the guidance (an endpoint's columns side by side, the Resolver outside the subnet span, no `min_gap_before: 170`) gives 1398×1582 at 8.6px, above the floor. Three rules still fail there:
  - R-border B5: the inbound and outbound endpoint overlays lie 7px apart. This is ticket 13's overlay pair. `min_gap_before: 24` on the outbound column does not move them; the hint asks for 147.
  - R-flow F3, near a bend of the outbound line.
  - R-fit.
  Without the hard shape hints on the two TGW–endpoint lines, F3 becomes F5 and the page grows to 1482px wide (8.1px).
- **Runtime is about 2× v1.3.0 over the corpus** (judged split candidates and take-back rebuilds). Per spec it stays small: Cloud WAN 5.8s, DNS 16s. Accepted while one spec stays under about 30s. If that is exceeded, limit `shrink_feedback` to document mode, or lower `SHRINK_BUILDS`.
- **`--no-check` skips the compact steps.** Both steps judge their candidates with the checker.
- **Label room is handled after the fact.** The column split does not reserve room for line labels. It is gated by `labels_on_line` and judged afterwards, so a split that leaves a label no room is rejected rather than avoided.

**Check (2026-12-17):** two Codex rounds on `compact`. Round 1 found 4 P1s, fixed in `8fcacc7`. Round 2 found 1 P1, 6 P2s and 1 P3; everything above was fixed in `0452978`, except the middle-value search and `pad_top`. The round-2 P1 repro (a split that moves a line end off a hand-placed node is refused) fails on `bfe34cb` and passes on `0452978`. The new gates reject none of the 813 corpus drafts. One cold reader run on the compact Cloud WAN example found no critical or major.

**Diff check of `bfe34cb..0452978` against round 2 (2026-12-17):**
- P1 `layout.py:3208` (an end without an arrowhead moved off its node) → `attached_ends` / `placement_lost`, applied in both `compact_tracks` and `shrink_feedback`. An unreadable draft rejects the candidate.
- P2 `layout.py:3196` → `badge_warnings`: a badge warning the chosen drawing did not have rejects the candidate.
- P2 `layout_split.py:126` → `_range` reads `xy: [col.X, …]` as column X, as `layout_route._end` does.
- P2 `layout_solve.py:3154` → the subtree's lines are re-planned with `layout_route.plan(sub)`.
- P2 `layout_solve.py:3158` → the subtree is solved with the whole `solve()`, `_separate_containers` included. It catches `LayoutError`, the parent of `SolveError`.
- P2 `layout_solve.py:3108` → `span_cols` of kept boxes are added to `used`.
- Left: P2 `layout.py:3236` (middle values) and P3 `whitespace.py:69` (`pad_top`), both listed above.

Each of the 6 fixes has a regression test that fails on `bfe34cb` and passes on `0452978`. The P1 test was run on both trees by the lead.

**DNS band and runtime (2026-12-17, v1.5.0 work):**
- **A row split does not help the DNS band.** The 158px between the DNS VPC's two AZs measured as:
  - 110px of `az_gap`, there because the Resolver sits on a row between the AZs;
  - 48px of feedback room kept for edges[9], whose shape it does not buy but which keeps badge 4 clear.
  No unrelated groups share those rows, so a mirrored row split was not built.
- **Narrowing `az_gap`** to a node inside the AZs' columns was tried on branch `az-band` (6d2b135). After review it was reverted: a line crossing the AZ columns between two side nodes, a box end and an `xy` node on a used row need the gap too. Left for later.
- **The take-back's redraw budget** (branch `az-band`, 25c59dd) skips idle requirements and stops at the first value that no longer shrinks. On the corpus vs 0483bda it drew 9 better, 2 mixed and 3 worse (`rt/gw-ret` in both slide modes, the NFW example as an untitled slide: 2–14px taller). The cause is greedy: a requirement found idle early is not retried after later take-backs. Not released. A second pass over skipped requirements while redraws remain would likely recover the three.
- **Runtime.** DNS b measured 81s on v1.3.0 and 122s on v1.4.0; the "16s" above is the ticket 12 spec (10s / 16s). About 79% of b's time went to the summary's LINE OVER TEXT hint trials. v1.5.0 judges each candidate with two single builds first: b now runs in about 30s, and drawings are byte-identical. Cloud WAN as a slide still takes 38s in the pipeline itself; profile it next.

**Height take-back (2026-12-17, v1.6.0 work):**
- A document's AZ gap with only a node beside the boxes is now a starting value, taken back after the drawing is chosen. Height alone counts as a gain when width and text are no worse. On DNS b, the App VPC gap goes 110 → 16 and the drawing 1286×1534 → 1286×1440.
- **Review.** Round 1 found 3 P1s (a line newly through a box, a placed badge off its line, a new label warning) and 4 smaller findings; all were fixed (e524aa6). Round 2 found 2 more P1s, both from items placed by coordinates (a `raw` line, a `step_at` point beside a raw line). Instead of a third round, the scope was narrowed (0e09f8d): a spec that places anything by coordinates (`raw`, `points`, a `step_at`/`label_at` point, `xy`) gets no redraw for height alone, and the summary says so. The two repros were checked by the lead: they fail on e524aa6 and pass on 0e09f8d.
- **Final numbers (v1.6 candidate vs v1.5.0, `--rule-checker scripts/rules.py:corpus`):** 48 better, 781 same, 0 worse. All 48 are documents, the same width, shorter by 3273px in total (median 80, max 192 on `trunk/merge-v3az`). Wall time 1.006×. DNS b 1286×1534 → 1286×1440 at 22s. Five corpus documents print "not tried" because they use `xy`.
- **Left from the review:**
  - The 16px bisection is not monotonic. When a middle value fails, a smaller value that would pass is not tried. The engine keeps the smallest value it finds, not the smallest possible.
  - A spec that places anything by coordinates is left as drawn, even where a shorter drawing would be safe.
  - The AZ boxes' columns count from the leftmost to the rightmost of the two boxes, so a node on an empty column between them keeps the full gap.
  - Twin VPCs whose open AZ pairs share rows gain nothing when one pair is shrunk alone, because the other keeps the height. Both end `NO_GAIN`. Trying twin pairs as one decision would get the height (440 vs 458px in the review's repro).
- Still open: the DNS VPC band (gap 126 → 119 only) is held by the step 5 line and its badge, and by the 48px of feedback room for edges[9]. The lower left of the DNS test stays empty because the Workload stack is taller than Network. Laying the AZs side by side would fix that, but it widens the drawing (h2: 1493 wide, 8.0px text).
- **Cold reader on `templates/multi-account-egress` (the one template v1.6 changes, 1528×908 → 1528×902):** no critical or major finding; one picture suffices. Minors:
  - Step ② sits on Egress RT, while the default route it describes is Spoke RT's; name the table in the step text.
  - Badge ① is on Workload A's line only.
  - Empty bands above and below the Network account. The template's `min_gap_before: 150` on rows `main` and `bot` holds the Network account between the two workloads. That is a vertical whitespace case for the template itself.
