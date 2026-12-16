"""The skill's version is one value: SKILL.md's metadata.version, the newest CHANGELOG.md entry
and (on a release commit) the vX.Y.Z tag all name it (CLAUDE.md, "Versioning")."""
import datetime
import re
import subprocess
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
NUM = r"(?:0|[1-9]\d*)"
SEMVER = re.compile(rf"^{NUM}\.{NUM}\.{NUM}$")
HEADING = re.compile(rf"^## \[({NUM}\.{NUM}\.{NUM})\] - (\d{{4}}-\d{{2}}-\d{{2}})$")
TAG = re.compile(rf"^v{NUM}\.{NUM}\.{NUM}$")


def parse_skill_version(text: str) -> str:
    """metadata.version of a SKILL.md text: the YAML between its first line `---` and the
    next `---` line, read as YAML (any quoting, any key order); the value must be a string."""
    lines = text.splitlines()
    assert lines and lines[0].rstrip() == "---", "SKILL.md does not start with a '---' line"
    try:
        end = next(i for i, ln in enumerate(lines[1:], 1) if ln.rstrip() == "---")
    except StopIteration:
        raise AssertionError("SKILL.md frontmatter has no closing '---' line")
    try:
        data = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError as err:
        raise AssertionError(f"SKILL.md frontmatter is not valid YAML: {err}")
    meta = data.get("metadata") if isinstance(data, dict) else None
    assert isinstance(meta, dict) and "version" in meta, "SKILL.md frontmatter has no metadata.version"
    version = meta["version"]
    assert isinstance(version, str), f"metadata.version must be a string (quote it), got {version!r}"
    return version


def changelog_headings(text: str) -> list:
    """Every line that starts a release entry (`## [`), well formed or not."""
    return [ln.rstrip() for ln in text.splitlines() if ln.startswith("## [")]


def heading_error(line: str):
    """Why a `## [` line is no `## [X.Y.Z] - YYYY-MM-DD` heading, or None."""
    m = HEADING.match(line)
    if not m:
        return "not '## [X.Y.Z] - YYYY-MM-DD'"
    try:
        datetime.date.fromisoformat(m.group(2))
    except ValueError:
        return f"{m.group(2)} is no date"
    return None


def parse_changelog_versions(text: str) -> list:
    """The versions of a CHANGELOG.md text, newest first. A malformed `## [` heading fails
    here: it is never passed over for the entry below it."""
    heads = changelog_headings(text)
    bad = [f"{h!r}: {heading_error(h)}" for h in heads if heading_error(h)]
    assert not bad, "CHANGELOG.md release heading(s) malformed: " + "; ".join(bad)
    return [HEADING.match(h).group(1) for h in heads]


def skill_version() -> str:
    return parse_skill_version((ROOT / "SKILL.md").read_text(encoding="utf-8"))


def changelog_versions() -> list:
    return parse_changelog_versions((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))


def _git(*args: str) -> str:
    """git's stdout in ROOT; None when git is missing, fails or times out."""
    try:
        p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


class Version(unittest.TestCase):
    def test_skill_version_is_semver(self):
        self.assertRegex(skill_version(), SEMVER)

    def test_changelog_headings_are_well_formed(self):
        heads = changelog_headings((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertTrue(heads, "CHANGELOG.md has no '## [X.Y.Z] - YYYY-MM-DD' entry")
        for h in heads:
            self.assertIsNone(heading_error(h), h)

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
        """A vX.Y.Z tag on HEAD names the version HEAD itself holds (the committed SKILL.md
        and CHANGELOG.md, not the work tree: the next release's edits sit there before its
        commit). Only in the skill's own repository: unpacked inside another one, git would
        answer with that project's tags."""
        top = _git("rev-parse", "--show-toplevel")
        if top is None:
            self.skipTest("git unavailable, or not a git work tree")
        if Path(top.strip()).resolve() != ROOT:
            self.skipTest("the skill is not the root of its git work tree")
        tags = _git("tag", "--points-at", "HEAD")
        if tags is None:
            self.skipTest("git tag failed")
        release = [t for t in tags.split() if TAG.match(t)]
        if not release:
            self.skipTest("no vX.Y.Z tag on HEAD")
        skill, changelog = _git("show", "HEAD:SKILL.md"), _git("show", "HEAD:CHANGELOG.md")
        if skill is None or changelog is None:
            self.skipTest("git show HEAD:SKILL.md / HEAD:CHANGELOG.md failed")
        version = parse_skill_version(skill)
        for t in release:
            self.assertEqual(t[1:], version, f"tag {t} on HEAD but its SKILL.md says {version}")
        self.assertEqual(parse_changelog_versions(changelog)[0], version)


class Parsing(unittest.TestCase):
    """The two parsers on text, apart from the files."""

    @staticmethod
    def skill(front: str) -> str:
        return f"---\nname: x\n{front}\n---\n\n# x\n\n---\n\nbody\n"

    def test_single_quoted_version(self):
        self.assertEqual(parse_skill_version(self.skill("metadata:\n  version: '1.2.3'")), "1.2.3")

    def test_another_metadata_key_first(self):
        self.assertEqual(
            parse_skill_version(self.skill('metadata:\n  author: someone\n  version: "1.2.3"')), "1.2.3")

    def test_dashes_inside_a_value_do_not_end_the_frontmatter(self):
        self.assertEqual(
            parse_skill_version(self.skill('description: a --- b\nmetadata:\n  version: "1.2.3"')), "1.2.3")

    def test_unclosed_quote_fails(self):
        with self.assertRaises(AssertionError):
            parse_skill_version(self.skill('metadata:\n  version: "1.2.3'))

    def test_unquoted_number_fails(self):
        with self.assertRaises(AssertionError):
            parse_skill_version(self.skill("metadata:\n  version: 1.2"))

    def test_missing_version_fails(self):
        with self.assertRaises(AssertionError):
            parse_skill_version(self.skill("metadata:\n  author: someone"))

    def test_well_formed_headings(self):
        text = "# Changelog\n\n## [1.2.0] - 2026-12-07\n\n### x\n\n## [1.1.0] - 2026-12-01\n"
        self.assertEqual(parse_changelog_versions(text), ["1.2.0", "1.1.0"])

    def test_malformed_newest_heading_is_not_passed_over(self):
        for bad in ("## [1.2.0] - 2026-12-7", "## [1.2.0] - 2026-02-30", "## [1.2] - 2026-12-07",
                    "## [1.2.0] 2026-12-07", "## [01.2.0] - 2026-12-07"):
            text = f"# Changelog\n\n{bad}\n\n## [1.1.0] - 2026-12-01\n"
            self.assertIsNotNone(heading_error(bad), bad)
            with self.assertRaises(AssertionError, msg=bad):
                parse_changelog_versions(text)


if __name__ == "__main__":
    unittest.main()
