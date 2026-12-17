import html
import tempfile
import unittest
from pathlib import Path

from build_site import SiteBuilder, format_mixed_fraction, nearest_metric_wrench, nearest_sae_wrench


class BuildSiteTests(unittest.TestCase):
    def test_math_helpers_match_app_specs(self) -> None:
        self.assertEqual(format_mixed_fraction(14.0 / 25.4), "35/64")
        wrench = nearest_sae_wrench(14.0)
        self.assertIsNotNone(wrench)
        self.assertEqual(wrench[0], '9/16"')
        self.assertEqual(wrench[1], "Slightly loose")

        metric_wrench = nearest_metric_wrench(0.5)
        self.assertIsNotNone(metric_wrench)
        self.assertEqual(metric_wrench[0], "13 mm")

    def test_generated_site_meets_scale_size_privacy_and_v1_safety(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dist"
            builder = SiteBuilder(out_dir)
            builder.build_all()

            self.assertGreaterEqual(len(builder.pages), 2500)
            self.assertLessEqual(len(builder.pages), 5000)

            self.assertTrue((out_dir / "CNAME").is_file())
            self.assertTrue((out_dir / ".nojekyll").is_file())
            self.assertTrue((out_dir / "robots.txt").is_file())
            self.assertTrue((out_dir / "sitemap.xml").is_file())
            self.assertTrue((out_dir / "privacy" / "index.html").is_file())
            self.assertTrue((out_dir / "numbertwist" / "index.html").is_file())
            self.assertFalse((out_dir / "v1").exists())

            numbertwist_html = (out_dir / "numbertwist" / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="privacypolicy"', numbertwist_html)
            self.assertIn("com.jozapps.NumberTwist", numbertwist_html)
            self.assertIn("Firebase Crashlytics", numbertwist_html)
            self.assertIn("support@jozapps.com", numbertwist_html)

            max_bytes = 0
            for page in builder.pages:
                html_file = out_dir / page.rel_path
                self.assertTrue(html_file.is_file(), f"Missing {page.rel_path}")
                raw = html_file.read_text(encoding="utf-8")
                size = len(raw.encode("utf-8"))
                max_bytes = max(max_bytes, size)
                self.assertLess(size, 35 * 1024, f"{page.rel_path} exceeded 35KB ({size})")
                self.assertIn('<meta name="color-scheme" content="light dark">', raw)
                self.assertNotIn("googlesyndication", raw)
                self.assertNotIn("doubleclick", raw)

            mm14 = html.unescape((out_dir / "convert" / "14-mm-to-inches-fraction" / "index.html").read_text(encoding="utf-8"))
            self.assertIn("35/64 in", mm14)
            self.assertIn('9/16"', mm14)
            self.assertIn("utm_campaign%3Dworkshop", mm14)

            flour120 = (out_dir / "baking" / "120-grams-ap-flour-to-cups" / "index.html").read_text(encoding="utf-8")
            self.assertIn("1.00 cups", flour120)
            self.assertIn("All-Purpose Flour", flour120)

            travel = (out_dir / "travel" / "usd-to-jpy-offline-chart" / "index.html").read_text(encoding="utf-8")
            self.assertIn("23 kg = 50.7 lb", travel)
            self.assertIn("utm_campaign%3Dtravel_fx", travel)


if __name__ == "__main__":
    unittest.main()
