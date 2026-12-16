# 02: Skip font-scale attempts that will be dropped

**Status:** wontfix (2026-12-16)

`render_readable` (layout.py ~1950) enlarges text up to twice. Measured over the whole corpus (828 runs):

| result | attempts | time |
|---|---|---|
| kept | 389 | 82 s |
| dropped: more check problems (text grew) | 321 | 342 s |
| dropped: text smaller | 29 | 5 s |
| dropped: trunk badge branches changed | 53 | 11 s |
| dropped: accepts / tier-0 / adds | 87 | 25 s |

Dropped attempts take about 384 s, 36% of the corpus's 1,068 s. Most of that (342 s) is dropped only after solve, route and check, so it cannot be known before the build. The last feedback round and `repair_headers` can lower the count, so an attempt cannot be cut off partway either.

"The target cannot be reached" is no skip rule. `nlb-mtls-reference-architecture` stays under 11px (7.98 → 9.63 → 10.43px) and keeps both enlargements: the keep rule (layout.py:2005-2031) is "not smaller, not worse", not "on target". A skip that keeps every drawing the same needs a proof found before the build, and none was found.
