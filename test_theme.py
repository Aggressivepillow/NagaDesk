import unittest
import theme

class Theme(unittest.TestCase):
    def contrast(self,fg,bg):
        low,high=sorted([theme.luminance(fg),theme.luminance(bg)])
        self.assertGreaterEqual((high+.05)/(low+.05),4.5,(fg,bg))

    def test_charcoal(self):
        for bg in [theme.BG,theme.PANEL,theme.FIELD,theme.HOVER,theme.TINT]:
            self.contrast(theme.TEXT,bg)
            self.contrast(theme.LILAC,bg)
        self.contrast(theme.MUTED,theme.BG)
        self.contrast(theme.DARK,theme.LILAC)

    def test_swatch_text(self):
        for color in ["#000000","#ffffff","#bea0ff","#777777","#ff0000","#00ff00","#0000ff"]:
            self.contrast(theme.swatch_ink(color),color)
