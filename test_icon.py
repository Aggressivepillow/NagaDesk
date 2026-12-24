"""The committed icon has every Windows size and ships with each kind of install."""
import unittest
from pathlib import Path

from PIL import Image

import install_local
import make_icon

HERE = Path(__file__).resolve().parent


class IconTest(unittest.TestCase):
    def test_sizes(self):
        with Image.open(HERE / "nagadesk.ico") as icon:
            self.assertEqual(icon.info["sizes"], {(n, n) for n in make_icon.SIZES})

    def test_wired_into_builds(self):
        for name in ("Build-Windows.cmd", ".github/workflows/windows.yml"):
            text = (HERE / name).read_text(encoding="utf8")
            self.assertIn("--icon nagadesk.ico", text, name)
            self.assertIn('--add-data "nagadesk.ico;."', text, name)
        self.assertIn("SetupIconFile=nagadesk.ico", (HERE / "NagaDesk.iss").read_text(encoding="utf8"))
        self.assertIn("nagadesk.ico", install_local.FILES)

    def test_installer_shortcuts_name_the_icon_file(self):
        # Start pins showed the old icon when shortcuts relied on the one inside the exe.
        text = (HERE / "NagaDesk.iss").read_text(encoding="utf8")
        self.assertIn('Source: "nagadesk.ico"; DestDir: "{app}"', text)
        shortcuts = [line for line in text.splitlines() if line.startswith('Name: "{userprograms}')]
        self.assertTrue(shortcuts)
        for line in shortcuts:
            self.assertIn(r'IconFilename: "{app}\nagadesk.ico"', line)


if __name__ == "__main__":
    unittest.main()
