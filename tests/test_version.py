"""The skill's version is one value: SKILL.md's metadata.version, the newest CHANGELOG.md entry
and (on a release commit) the vX.Y.Z tag all name it (CLAUDE.md, "Versioning")."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")


def skill_version() -> str:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    front = text.split("---", 2)[1]
    m = re.search(r'^metadata:\s*\n\s+version:\s*"?([^"\n]+)"?\s*$', front, re.M)
    assert m, "SKILL.md frontmatter has no metadata.version"
    return m.group(1).strip()


def changelog_versions() -> list:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    return re.findall(r"^## \[(\d+\.\d+\.\d+)\] - \d{4}-\d{2}-\d{2}$", text, re.M)


class Version(unittest.TestCase):
    def test_skill_version_is_semver(self):
        self.assertRegex(skill_version(), SEMVER)

    def test_changelog_newest_entry_is_the_skill_version(self):
        versions = changelog_versions()
        self.assertTrue(versions, "CHANGELOG.md has no '## [X.Y.Z] - YYYY-MM-DD' entry")
        self.assertEqual(versions[0], skill_version())

    def test_changelog_entries_descend(self):
        keys = [tuple(map(int, v.split("."))) for v in changelog_versions()]
        self.assertEqual(keys, sorted(keys, reverse=True))
        self.assertEqual(len(keys), len(set(keys)))

    def test_changelog_links_every_entry(self):
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        for v in changelog_versions():
            self.assertIn(f"[{v}]: ", text, f"no link line for [{v}]")

    def test_tag_on_head_matches(self):
        try:
            tags = subprocess.run(["git", "tag", "--points-at", "HEAD"], cwd=ROOT, capture_output=True,
                                  text=True, timeout=10).stdout.split()
        except (OSError, subprocess.SubprocessError):
            self.skipTest("git unavailable")
        release = [t for t in tags if re.match(r"^v\d+\.\d+\.\d+$", t)]
        for t in release:
            self.assertEqual(t[1:], skill_version(), f"tag {t} on HEAD but SKILL.md says {skill_version()}")


if __name__ == "__main__":
    unittest.main()
