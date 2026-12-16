"""The guidance names the engine's next: lines by ID and quotes only their heads (design 8.2-1):
references/text_fit.md's table holds every NEXT ID once, and the line heads the guidance quotes
are heads the engine prints — collected from what layout.main() really prints, not from the
source text."""
import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import layout  # noqa: E402

DOCS = [ROOT / "SKILL.md", *sorted((ROOT / "references").glob("*.md"))]
QUOTE = re.compile(r"`([A-Za-z][A-Za-z ]*:?)` lines?\b")

# Every "`<head>` line(s)" the guidance writes, listed here on purpose: a head misspelt in a
# document (`stroy:`) or a new one changes this set and fails the test until it is listed.
ENGINE_HEADS = {"next:", "REQUEST", "request:", "steps:", "story:", "no line:",    # layout_story, next_action
                "rule:", "warning:", "try:", "fix:"}                                 # the check and the rules
OTHER_QUOTES = {"EDIT",          # starting_points.md: the templates' `# EDIT` lines
                "fork", "points", "y flow",     # layout_spec.md: spec keys and --explain rows
                "note:"}         # diagram_guide.md, quick_reference.md: the drawing's note lines

EC2 = "service/Amazon-EC2"
# One small spec that makes the engine print every story head: two steps no line joins, a
# node no line reaches, and a request item that is not drawn.
STORY = {"name": "heads", "cols": ["c1", "c2", "c3", "c4", "c5"], "rows": ["r"],
         "nodes": [{"id": n, "icon": EC2, "label": n.upper(), "at": [f"c{i + 1}", "r"]} for i, n in enumerate("abcde")],
         "edges": [{"e": "a -> b", "step": 1}, {"e": "c -> d", "step": 2}],
         "note": {"steps": [["A → B", "one"], ["C → D", "two"]]},
         "request": {"items": [{"what": "a queue", "has": "q"}]}}
CHECKED = ROOT / "tests/corpus/xy/xy-off.layout.yaml"      # a rule: and warning: lines
PROBLEM = ROOT / "tests/corpus/xy/xy-cross.layout.yaml"    # a check problem with fix: / try:


def printed_heads(*argv) -> set:
    """The head of every line one layout.main() run prints: its first word(s) up to the colon,
    or the bare capital word a problem line starts with."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        layout.main([str(a) for a in argv])
    heads = set()
    for line in out.getvalue().splitlines():
        m = re.match(r"\s*([a-z][a-z ]*:)(?:\s|$)|([A-Z]+)\s", line)
        if m:
            heads.add(m[1] or m[2])
    return heads


class Guidance(unittest.TestCase):
    def test_text_fit_table_lists_every_next_id_once(self):
        text = (ROOT / "references/text_fit.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| (N\d+) \|", text, re.M)
        self.assertEqual(sorted(rows), sorted(layout.NEXT))
        self.assertEqual(len(rows), len(set(rows)))

    def test_next_templates_start_with_the_head(self):
        for key, template in layout.NEXT.items():
            self.assertTrue(template.startswith("next: "), key)

    def test_the_guidance_quotes_only_the_listed_heads(self):
        quoted = {head for path in DOCS for head in QUOTE.findall(path.read_text(encoding="utf-8"))}
        self.assertEqual(quoted, ENGINE_HEADS | OTHER_QUOTES)

    def test_quoted_heads_are_printed_heads(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "heads.layout.json"
            src.write_text(json.dumps(STORY), encoding="utf-8")
            printed = printed_heads(src, "-o", Path(tmp) / "heads.svg")
            printed |= printed_heads(CHECKED, "--mode", "document", "-o", Path(tmp) / "checked.svg")
            printed |= printed_heads(PROBLEM, "--mode", "document", "-o", Path(tmp) / "problem.svg")
        self.assertEqual(ENGINE_HEADS - printed, set())


if __name__ == "__main__":
    unittest.main()
