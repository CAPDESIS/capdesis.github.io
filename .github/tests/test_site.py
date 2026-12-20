"""Offline smoke tests run against the actual GitHub Pages files."""

import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[2]
SITE = "https://capdesis.github.io/"
PRODUCT = "photos_class/index.html"
PRIVACY = "photos_class/privacy.html"


class Page(HTMLParser):
    def __init__(self, name):
        super().__init__()
        self.urls = []
        self.ids = set()
        self.meta = {}
        self.tags = set()
        self.feed((ROOT / name).read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        fields = dict(attrs)
        if "id" in fields:
            self.ids.add(fields["id"])
        if "http-equiv" in fields:
            self.meta[fields["http-equiv"].lower()] = fields["content"]
        for key in ("href", "src"):
            if key in fields:
                self.urls.append(fields[key])
        if "srcset" in fields:
            self.urls.extend(x.split()[0] for x in fields["srcset"].split(","))


class Site(unittest.TestCase):
    def test_navigation(self):
        root = Page("index.html")
        self.assertEqual(root.meta["refresh"], "0; url=photos_class/")
        self.assertIn("photos_class/", root.urls)
        self.assertIn("privacy.html", Page(PRODUCT).urls)
        self.assertIn("index.html", Page(PRIVACY).urls)

    def test_static_pages(self):
        for name in (PRODUCT, PRIVACY):
            page = Page(name)
            self.assertIn("title", page.tags)
            self.assertNotIn("script", page.tags)
            directives = {
                x.strip() for x in page.meta["content-security-policy"].split(";")
            }
            self.assertTrue(
                {"default-src 'none'", "base-uri 'none'", "form-action 'none'"}
                <= directives
            )

    def test_local_files_and_fragments(self):
        for name in ("index.html", PRODUCT, PRIVACY):
            for link in Page(name).urls:
                with self.subTest(page=name, link=link):
                    url = urlsplit(urljoin(SITE + name, link))
                    self.assertEqual(url.scheme, "https")
                    if url.netloc != urlsplit(SITE).netloc:
                        continue
                    target = (ROOT / unquote(url.path).lstrip("/")).resolve()
                    self.assertTrue(target.is_relative_to(ROOT))
                    if target.is_dir():
                        target = target / "index.html"
                    self.assertTrue(target.is_file())
                    self.assertGreater(target.stat().st_size, 0)
                    if url.fragment:
                        self.assertIn(unquote(url.fragment), Page(target).ids)


if __name__ == "__main__":
    unittest.main()
