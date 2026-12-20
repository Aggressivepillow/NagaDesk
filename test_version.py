"""Keeps the version in one place: version.py.

Fails when a release bumps version.py but forgets the user-facing docs, or
when someone types a version back into code or build scripts.
"""
import re
import unittest
from pathlib import Path

from version import VERSION

HERE = Path(__file__).resolve().parent
# Phrases in the docs that must always show the current version.
DOC_PATTERNS = (r"NagaDesk (\d+\.\d+)\b", r"VERSION (\d+\.\d+)\b", r"Setup-(\d+\.\d+)\.exe")
DOCS = ("README.txt", "START-HERE.txt")
# Hand-typed versions that used to live in code and build files.
CODE_PATTERNS = (r"NagaDesk\s+/\s+\d+\.\d+", r"NagaDesk \d+\.\d+ ", r"Setup-\d+\.\d+",
                 r"AppVersion=\d", r"[\"']\d+\.\d+-[\"']")


class VersionTest(unittest.TestCase):
    def test_format(self):
        self.assertRegex(VERSION, r"^\d+\.\d+(\.\d+)?$")

    def test_docs_match(self):
        for name in DOCS:
            text = (HERE / name).read_text(encoding="utf8")
            found = [m for pattern in DOC_PATTERNS for m in re.findall(pattern, text)]
            self.assertTrue(found, name)
            self.assertEqual(set(found), {VERSION}, name)

    def test_no_hardcoded_versions(self):
        files = [f for f in HERE.iterdir()
                 if f.suffix in (".py", ".cmd", ".iss") and not f.name.startswith("test_")
                 and f.name != "version.py"]
        files.append(HERE / ".github" / "workflows" / "windows.yml")
        for f in files:
            text = f.read_text(encoding="utf8")
            for pattern in CODE_PATTERNS:
                self.assertIsNone(re.search(pattern, text), f"{f.name}: {pattern}")


if __name__ == "__main__":
    unittest.main()
