"""The guidance names the engine's next: lines by ID and quotes only their heads (design 8.2-1):
references/text_fit.md's table holds every NEXT ID once, and the line heads the guidance quotes
are heads the engine prints."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import layout  # noqa: E402

HEADS = ("next:", "REQUEST", "request:", "steps:", "story:", "no line:")


class Guidance(unittest.TestCase):
    def test_text_fit_table_lists_every_next_id_once(self):
        text = (ROOT / "references/text_fit.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| (N\d+) \|", text, re.M)
        self.assertEqual(sorted(rows), sorted(layout.NEXT))
        self.assertEqual(len(rows), len(set(rows)))

    def test_next_templates_start_with_the_head(self):
        for key, template in layout.NEXT.items():
            self.assertTrue(template.startswith("next: "), key)

    def test_quoted_heads_are_printed_heads(self):
        docs = [ROOT / "SKILL.md", *sorted((ROOT / "references").glob("*.md"))]
        quoted = set()
        for path in docs:
            for head in re.findall(r"`([A-Za-z][A-Za-z ]*:?)` lines?\b", path.read_text(encoding="utf-8")):
                if head in HEADS or head.rstrip(":") + ":" in HEADS:
                    quoted.add(head)
        self.assertTrue(quoted, "the guidance quotes no engine line head")
        src = (ROOT / "scripts/layout.py").read_text(encoding="utf-8") + \
            (ROOT / "scripts/layout_story.py").read_text(encoding="utf-8")
        for head in quoted:
            self.assertIn(head if head.endswith(":") or head == "REQUEST" else head + ":", src, head)


if __name__ == "__main__":
    unittest.main()
