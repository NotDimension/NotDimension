import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts.sync_portfolio_theme import parse_theme, recolor_svg, render_readme, sync

CSS = """
:root {
 --background: 0 0% 95%;
 --foreground: 0 0% 12%;
 --card: #ffffff;
 --muted-foreground: 0 0% 35%;
 --primary: 210 70% 35%;
 --accent: 210 80% 50%;
 --accent-foreground: #ffffff;
 --border: 0 0% 70%;
}
.dark {
 --background: 0 0% 15%;
 --foreground: #eeeeee;
 --card: 0 0% 20%;
 --muted-foreground: 0 0% 70%;
 --primary: 210 70% 45%;
 --accent: 210 80% 60%;
 --accent-foreground: #121212;
 --border: 0 0% 60% / .5;
}
"""
SVG = '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="#252525" stroke="#ECB935"/><text fill="#A9C991">Client</text><image href="data:image/png;base64,AAAA"/></svg>'

class ThemeTests(unittest.TestCase):
    def test_theme_modes_and_alpha(self):
        t = parse_theme(CSS)
        self.assertNotEqual(t["dark"]["brand"], t["light"]["brand"])
        self.assertEqual(t["dark"]["bg"], "#262626")
        self.assertEqual(t["dark"]["border"], "#606060")

    def test_repeat_sync_preserves_client_color_and_image(self):
        t = parse_theme(CSS)["dark"]
        a = recolor_svg(SVG, t, "dark")
        self.assertIn('data-theme-fill="bg"', a)
        self.assertIn('fill="#A9C991"', a)
        self.assertIn('data:image/png;base64,AAAA', a)
        self.assertEqual(a, recolor_svg(a, t, "dark"))
        b = recolor_svg(a, {**t, "brand": "#FF0055"}, "dark")
        self.assertIn('stroke="#FF0055"', b)

    def test_theme_url_changes_only_images(self):
        t = parse_theme(CSS)
        old = '<a href="https://example.com"><img src="https://img.shields.io/badge/PORTFOLIO-ECB935?style=for-the-badge&amp;logo=github&amp;logoColor=252525"></a>'
        updated = render_readme(old, t)
        self.assertIn('href="https://example.com"', updated)
        self.assertIn("PORTFOLIO-" + t["dark"]["accent"][1:], updated)
        self.assertEqual(updated, render_readme(updated, t))

    def test_invalid_css_does_not_change_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "assets").mkdir()
            p = root / "assets" / "banner-dark.svg"
            p.write_text(SVG)
            (root / "README.md").write_text("hello")
            with self.assertRaises(ValueError):
                sync(root, ":root { --background: #fff; }")
            self.assertEqual(p.read_text(), SVG)
            changed, _ = sync(root, CSS)
            self.assertEqual(changed, 2)
            self.assertEqual(sync(root, CSS)[0], 0)

if __name__ == "__main__":
    unittest.main()
