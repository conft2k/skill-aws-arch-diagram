# Fewer re-runs: where a skill session spends its time

**Status:** ready-for-agent (2026-12-16)

## Question

The user's hypothesis: a skill session spends most of its time re-checking the first drawing inside the skill.

## Findings (2026-12-16)

The report and its review are in the session scratchpad, not kept: `perf-report.md`, reviewed by Codex astra (`perf-review.md`, 7 findings, all taken).

- **Sessions.** 17 drawing subagent transcripts. Time after the first draft: 84% (astra's recount over 16: 87%). `layout.py` runs take 8% of that (astra: 10%), PNG reads and export take about 3%. The remaining ~86% is time outside tools: model turns, reworking one diagram, and writing other diagrams, which the timestamps cannot separate. 8,119 s is a sum over agents that ran in parallel. For example, 10 deck agents sum to 3,824 s but took 1,454 s of wall time.
- **Causes seen.**
  - Hand polishing after "Layout OK", to match a deck house style, through `post.py`.
  - Chasing an R-fit that stays: `text_scale` and width re-runs (SKILL.md step 6, "no rule violations remain").
  - Re-running a whole batch of 8–11 specs for one change.
- **Engine, one run.**
  - Large specs take 5–7 s.
  - Rebuilds and re-checks after the first build take about 90% of a run.
  - Build time is only part of the total: on bedrock-dx, 11 builds take 2.19 s, `check_layout.run_checks` 2.36 s, the run 5.60 s.
  - `layout_route.draw` takes 57–59% of serverless and engine2 but 32% of bedrock-dx.

## Cloud WAN service insertion baseline (v1.1.1)

- **Test.** A request no corpus spec covers: 2 regions, prod / dev / inspection VPCs, send-via single and dual hop, send-to egress, two numbered flows. The request is `cwan-si-request.md`; the spec the baseline delivered is `cwan-si-base.layout.yaml`.
- **Run.** One sonnet subagent on a v1.1.1 snapshot:
  - 555 s in all, first draft at 157 s, 72% after it
  - 18 `layout.py` calls (about 26 with loop runs), 207 s of `layout.py` (37%), 5 PNG reads
  - about 12 runs spent tuning `text_scale`
- **Engine.** The final spec takes 14.6 s a run. Of that, 8.7 s (60%) is the summary's hint search: `line_over_text_tip` redraws the whole drawing twice for one LINE OVER TEXT, and finds no change that clears it.
- **Quality.** "Layout OK" with no rule violations, but the render is wrong:
  - flow 1 step 5 ("eu edge → Dev EC2") sits on the us-east-1 development line
  - the backbone and the inspection line cross beside the eu-west-1 edge
  - the segment policy caption repeats four times
  - the checker catches none of these.

## Tickets

- [01](tickets/01-stop-rules.md): guidance, an end to each re-run loop. Done in bd817f9; checking against the baseline now.
- [02](tickets/02-font-scale-skip.md): engine, skip font-scale attempts that will be dropped. Wontfix.
- [03](tickets/03-summary-hint-redraws.md): engine, the summary's hint-search redraws. Waiting on the user's decision.
- [04](tickets/04-fix-pass-auto-only.md): engine, `fix_pass` plans only auto fixes. Wontfix until proven.
- [05](tickets/05-step-on-wrong-line.md): a quality gap the checker misses, a numbered step on a line of another path.
- [06](tickets/06-overlay-title-blocks-vertical-line.md): engine, an overlay title blocks a vertical line and feedback widens in vain
- [07](tickets/07-two-badges-on-one-line.md): engine, two flows on one line keep one badge
- [08](tickets/08-overlay-nesting-and-border-clearance.md): engine, nested overlay header room and border clearance
