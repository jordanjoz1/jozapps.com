from __future__ import annotations

import html
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from build_site import SiteBuilder, format_mixed_fraction, nearest_metric_wrench, nearest_sae_wrench

# External URL contracts referenced by Google Play Console listings and Android apps.
# Changing or removing any of these paths/anchors requires updating the corresponding
# external Play Console declaration or app build at the same time.
EXTERNAL_URL_CONTRACTS: list[dict[str, object]] = [
    {
        "external_consumer": "Unit Converter Play Console -> App content -> Privacy policy (http://jozapps.com/)",
        "rel_path": "index.html",
        "required_ids": ["privacy-policy"],
        "required_text": [
            "Privacy Policy",
            "TERMS OF SERVICE",
            "Google Analytics",
            "support@jozapps.com",
        ],
    },
    {
        "external_consumer": "jozapps.com footer & Unit Converter standalone Privacy & Terms (/privacy/)",
        "rel_path": "privacy/index.html",
        "required_ids": [],
        "required_text": [
            "Privacy Policy",
            "TERMS OF SERVICE",
            "support@jozapps.com",
            "/numbertwist/#privacypolicy",
        ],
    },
    {
        "external_consumer": (
            "Number Twist Play Console -> App content -> Privacy policy "
            "(https://jozapps.com/numbertwist/#privacypolicy and legacy http://jozapps.com/numbertwist#privacypolicy)"
        ),
        "rel_path": "numbertwist/index.html",
        "required_ids": ["privacypolicy"],
        "required_text": [
            "Privacy Policy",
            "com.jozapps.NumberTwist",
            "Firebase Analytics",
            "Firebase Crashlytics",
            "Google Play Games Services",
            "support@jozapps.com",
        ],
    },
    {
        "external_consumer": "Number Twist Android Daily Twist share link (https://jozapps.com/numbertwist/daily/)",
        "rel_path": "numbertwist/daily/index.html",
        "required_ids": [],
        "required_text": [
            "Number Twist",
            "Daily Twist",
        ],
    },
]


class _LinkAndIdParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.internal_hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        elem_id = attr_map.get("id")
        if elem_id:
            self.ids.add(elem_id)
        href = attr_map.get("href")
        if href and href.startswith("/") and not href.startswith("//"):
            self.internal_hrefs.append(href)


class BuildSiteTests(unittest.TestCase):
    _tmp_dir: tempfile.TemporaryDirectory[str]
    out_dir: Path
    builder: SiteBuilder

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp_dir = tempfile.TemporaryDirectory()
        cls.out_dir = Path(cls._tmp_dir.name) / "dist"
        cls.builder = SiteBuilder(cls.out_dir)
        cls.builder.build_all()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp_dir.cleanup()

    def _parse_page(self, rel_path: str) -> tuple[str, _LinkAndIdParser]:
        raw = (self.out_dir / rel_path).read_text(encoding="utf-8")
        parser = _LinkAndIdParser()
        parser.feed(raw)
        return raw, parser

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
        self.assertGreaterEqual(len(self.builder.pages), 2500)
        self.assertLessEqual(len(self.builder.pages), 5000)

        self.assertTrue((self.out_dir / "CNAME").is_file())
        self.assertTrue((self.out_dir / ".nojekyll").is_file())
        self.assertTrue((self.out_dir / "robots.txt").is_file())
        self.assertTrue((self.out_dir / "sitemap.xml").is_file())
        self.assertTrue((self.out_dir / "privacy" / "index.html").is_file())
        self.assertTrue((self.out_dir / "numbertwist" / "index.html").is_file())
        self.assertTrue((self.out_dir / "numbertwist" / "daily" / "index.html").is_file())
        self.assertTrue((self.out_dir / "numbertwist" / "daily" / "daily_overrides.json").is_file())
        self.assertTrue((self.out_dir / "numbertwist" / "daily" / "fonts" / "anudrg.ttf").is_file())
        self.assertTrue((self.out_dir / "numbertwist" / "daily" / "favicon.svg").is_file())
        self.assertFalse((self.out_dir / "v1").exists())

        for page in self.builder.pages:
            html_file = self.out_dir / page.rel_path
            self.assertTrue(html_file.is_file(), f"Missing {page.rel_path}")
            raw = html_file.read_text(encoding="utf-8")
            size = len(raw.encode("utf-8"))
            self.assertLess(size, 35 * 1024, f"{page.rel_path} exceeded 35KB ({size})")
            self.assertIn('<meta name="color-scheme" content="light dark">', raw)
            self.assertNotIn("googlesyndication", raw)
            self.assertNotIn("doubleclick", raw)

        mm14 = html.unescape((self.out_dir / "convert" / "14-mm-to-inches-fraction" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("35/64 in", mm14)
        self.assertIn('9/16"', mm14)
        self.assertIn("utm_campaign%3Dworkshop", mm14)

        flour120 = (self.out_dir / "baking" / "120-grams-ap-flour-to-cups" / "index.html").read_text(encoding="utf-8")
        self.assertIn("1.00 cups", flour120)
        self.assertIn("All-Purpose Flour", flour120)

        travel = (self.out_dir / "travel" / "usd-to-jpy-offline-chart" / "index.html").read_text(encoding="utf-8")
        self.assertIn("23 kg = 50.7 lb", travel)
        self.assertIn("utm_campaign%3Dtravel_fx", travel)

    def test_external_play_store_and_app_contracts(self) -> None:
        for contract in EXTERNAL_URL_CONTRACTS:
            consumer = str(contract["external_consumer"])
            rel_path = str(contract["rel_path"])
            target = self.out_dir / rel_path
            self.assertTrue(
                target.is_file(),
                f"External contract broken for [{consumer}]: missing {rel_path}. "
                "Update the Play Console / app link if this URL intentionally moved.",
            )
            raw, parsed = self._parse_page(rel_path)
            for req_id in contract["required_ids"]:
                self.assertIn(
                    req_id,
                    parsed.ids,
                    f"External contract broken for [{consumer}]: missing id={req_id!r} in {rel_path}. "
                    "Update the Play Console URL fragment if this anchor changed.",
                )
            for snippet in contract["required_text"]:
                self.assertIn(
                    snippet,
                    raw,
                    f"External contract broken for [{consumer}]: missing {snippet!r} in {rel_path}.",
                )

        # ServiceFactory.java in Unit Converter hits https://jozapps.com/v1/latest
        self.assertFalse(
            (self.out_dir / "v1").exists(),
            "Generator must never write under v1/ so /v1/latest currency rates are preserved on gh-pages.",
        )

    def test_homepage_is_multi_app_hub_and_converter_lives_under_subpages(self) -> None:
        home_raw, home_parsed = self._parse_page("index.html")
        self.assertIn("com.jozapps.MetricConverter", home_raw)
        self.assertIn("com.jozapps.NumberTwist", home_raw)
        self.assertIn("Simple app for converting common units in the Metric and English systems of measurement.", home_raw)
        self.assertIn("reviewId=17543553355018552867", home_raw)
        self.assertIn("reviewId=10864128276848380156", home_raw)
        self.assertIn("reviewId=04999477731577989697", home_raw)
        self.assertIn("reviewId=14979534381353437290", home_raw)
        self.assertNotIn('data-calc="linear"', home_raw)
        for expected_href in ("/convert/", "/baking/", "/travel/", "/charts/", "/numbertwist/", "/numbertwist/daily/", "/privacy/"):
            self.assertIn(expected_href, home_parsed.internal_hrefs)

        convert_raw, convert_parsed = self._parse_page("convert/index.html")
        self.assertIn('data-calc="linear"', convert_raw)
        for expected_href in (
            "/convert/14-mm-to-inches-fraction/",
            "/baking/",
            "/travel/",
            "/charts/metric-to-sae-wrench-equivalents/",
            "/de/umrechnen/",
        ):
            self.assertIn(expected_href, convert_parsed.internal_hrefs)

    def test_internal_links_and_anchors_resolve_across_key_pages(self) -> None:
        key_pages = [
            "index.html",
            "privacy/index.html",
            "numbertwist/index.html",
            "convert/index.html",
            "baking/index.html",
            "travel/index.html",
            "charts/index.html",
            "de/umrechnen/index.html",
            "es/convertir/index.html",
            "pt/converter/index.html",
            "fr/convertir/index.html",
        ]
        id_cache: dict[str, set[str]] = {}

        for src_rel in key_pages:
            _, parsed = self._parse_page(src_rel)
            for href in parsed.internal_hrefs:
                path_part, _, fragment = href.partition("#")
                stripped = path_part.lstrip("/")
                if not stripped:
                    target_rel = "index.html"
                elif stripped.endswith("/"):
                    target_rel = f"{stripped}index.html"
                elif "." in Path(stripped).name:
                    target_rel = stripped
                else:
                    target_rel = f"{stripped}/index.html"

                target_file = self.out_dir / target_rel
                self.assertTrue(
                    target_file.is_file(),
                    f"Broken internal link {href!r} in {src_rel}: {target_rel} does not exist",
                )
                if fragment:
                    if target_rel not in id_cache:
                        _, target_parsed = self._parse_page(target_rel)
                        id_cache[target_rel] = target_parsed.ids
                    self.assertIn(
                        fragment,
                        id_cache[target_rel],
                        f"Broken anchor {href!r} in {src_rel}: id={fragment!r} not found in {target_rel}",
                    )

        sitemap_convert = (self.out_dir / "sitemap-convert.xml").read_text(encoding="utf-8")
        for expected_url in (
            "https://jozapps.com/",
            "https://jozapps.com/privacy/",
            "https://jozapps.com/numbertwist/",
            "https://jozapps.com/numbertwist/daily/",
            "https://jozapps.com/convert/",
        ):
            self.assertIn(f"<loc>{expected_url}</loc>", sitemap_convert)

    def test_deploy_workflow_enforces_tests_and_v1_preservation(self) -> None:
        workflow_path = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "deploy-site.yml"
        self.assertTrue(workflow_path.is_file(), f"Missing workflow at {workflow_path}")
        workflow = workflow_path.read_text(encoding="utf-8")
        self.assertIn("python3 -m unittest discover -s generator", workflow)
        self.assertIn("test ! -e dist/v1", workflow)
        self.assertIn("keep_files: true", workflow)


if __name__ == "__main__":
    unittest.main()
