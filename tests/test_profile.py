import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts.check_profile import validate, image_urls
from scripts.refresh_dashboard import calculate, render_heatmap

TODAY = date(2026, 12, 14)

def payload(last):
    counts = [0] * (365 - len(last)) + last
    return {"contributions": [{"date": (TODAY - timedelta(days=364-i)).isoformat(), "count": n} for i,n in enumerate(counts)]}

class CalendarTests(unittest.TestCase):
    def test_streaks_and_total(self):
        result = calculate(payload([2, 1, 0, 3, 4, 0]), TODAY)
        self.assertEqual(result["stat-total"], "10")
        self.assertEqual(result["stat-current"], "2")
        self.assertEqual(result["stat-longest"], "2")

    def test_zero_activity_is_valid(self):
        result = calculate(payload([]), TODAY)
        self.assertEqual(result["stat-total"], "0")
        self.assertEqual(result["stat-current"], "0")

    def test_incomplete_or_invalid_data_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate({"contributions": payload([1])["contributions"][1:]}, TODAY)
        with self.assertRaises(ValueError):
            calculate(payload([1.5]), TODAY)

    def test_heatmap_contains_real_dates(self):
        svg = '<svg><g id="heatmap"></g></svg>'
        result = render_heatmap(svg, payload([7]), TODAY, "dark")
        self.assertIn("2026-12-14: 7 contributions", result)
        self.assertEqual(result.count("<rect "), 365)

class AssetTests(unittest.TestCase):
    def test_local_and_raw_images(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "assets").mkdir()
            image = root / "assets" / "ok.svg"
            image.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            (root / "README.md").write_text('<picture><source srcset="https://raw.githubusercontent.com/owner/repo/main/assets/ok.svg"><img src="./assets/ok.svg"></picture>')
            self.assertEqual(validate(root, "owner/repo"), [])
            pinned = "https://raw.githubusercontent.com/owner/repo/" + "a" * 40 + "/assets/ok.svg"
            (root / "README.md").write_text(f'<img src="{pinned}">')
            self.assertEqual(validate(root, "owner/repo"), [])
            image.write_text('<svg xmlns="http://www.w3.org/2000 · svg"/>')
            self.assertTrue(validate(root, "owner/repo"))
            image.unlink()
            self.assertTrue(validate(root, "owner/repo"))

    def test_markdown_image_and_traversal(self):
        self.assertEqual(image_urls("![Example](./assets/example.svg)"), ["./assets/example.svg"])
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "README.md").write_text('<img src="../outside.svg">')
            self.assertIn("escapes repository", validate(root, "owner/repo")[0])

if __name__ == "__main__":
    unittest.main()
