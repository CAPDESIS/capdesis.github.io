"""Offline smoke tests run against the actual GitHub Pages files."""

import importlib.util
import json
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[2]
SITE = "https://capdesis.github.io/"
NOT_FOUND = "404.html"
PRODUCT = "photos_class/index.html"
PRIVACY = "photos_class/privacy.html"


class Page(HTMLParser):
    def __init__(self, name):
        super().__init__()
        self.urls = []
        self.ids = set()
        self.meta = {}
        self.named = {}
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
        if "name" in fields:
            self.named[fields["name"].lower()] = fields.get("content", "")
        for key in ("href", "src"):
            if key in fields:
                self.urls.append(fields[key])
        if "srcset" in fields:
            self.urls.extend(x.split()[0] for x in fields["srcset"].split(","))


class Site(unittest.TestCase):
    def test_navigation(self):
        # The legacy Photos Class mirror is retired (#5): every entry point
        # redirects to the canonical product/org sites, noindexed, instead
        # of serving the stale 27 MXN prototype page.
        root = Page("index.html")
        self.assertEqual(root.meta["refresh"], "0; url=https://capdesis.com/")
        self.assertIn("https://capdesis.com/", root.urls)
        self.assertIn("noindex", root.named["robots"])
        product = Page(PRODUCT)
        self.assertEqual(
            product.meta["refresh"], "0; url=https://classphotos.com.mx/"
        )
        self.assertIn("https://classphotos.com.mx/", product.urls)
        self.assertIn("noindex", product.named["robots"])
        privacy = Page(PRIVACY)
        self.assertEqual(
            privacy.meta["refresh"],
            "0; url=https://classphotos.com.mx/privacy.html",
        )
        self.assertIn("https://classphotos.com.mx/privacy.html", privacy.urls)
        self.assertIn("noindex", privacy.named["robots"])
        not_found = Page(NOT_FOUND)
        self.assertIn("noindex", not_found.named["robots"])
        self.assertNotIn("refresh", not_found.meta)
        self.assertIn("https://capdesis.com/", not_found.urls)
        self.assertIn("https://classphotos.com.mx/", not_found.urls)

    def test_no_stale_classphotos_content(self):
        stale = (
            "27 MXN",
            "1.99 USD",
            "No hay servidor nuestro",
            "No pedimos correo",
        )
        for name in ("index.html", NOT_FOUND, PRODUCT, PRIVACY):
            text = (ROOT / name).read_text(encoding="utf-8")
            for needle in stale:
                with self.subTest(page=name, needle=needle):
                    self.assertNotIn(needle, text)

    def test_static_pages(self):
        for name in (NOT_FOUND, PRODUCT, PRIVACY):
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
        for name in ("index.html", NOT_FOUND, PRODUCT, PRIVACY):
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

    def _load_builder(self):
        spec = importlib.util.spec_from_file_location(
            "build_pages_site", ROOT / "scripts" / "build_pages_site.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_build_pages_site_and_version_json(self):
        builder = self._load_builder()
        sha = "a" * 40
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "_site"
            builder.build_site(ROOT, out, sha)
            version = json.loads((out / "version.json").read_text(encoding="utf-8"))
            self.assertEqual(
                version,
                {"sha": sha, "repo": "CAPDESIS/capdesis.github.io"},
            )
            for kept in ("index.html", "404.html", "photos_class/index.html", "photos_class/privacy.html"):
                self.assertTrue((out / kept).is_file(), f"missing {kept}")
            for excluded in (".github", "scripts", "README.md", "AGENTS.md"):
                self.assertFalse((out / excluded).exists(), f"should exclude {excluded}")

    def test_build_pages_site_rejects_bad_sha(self):
        builder = self._load_builder()
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ("", "abc123", "z" * 40, "a" * 39):
                with self.subTest(sha=bad):
                    with self.assertRaises(ValueError):
                        builder.build_site(ROOT, Path(tmp) / "_site", bad)

    def test_deploy_pages_workflow_hardening(self):
        wf = (ROOT / ".github" / "workflows" / "deploy-pages.yml").read_text(encoding="utf-8")
        self.assertIn("runs-on: ubuntu-latest", wf)
        self.assertNotIn("self-hosted", wf)
        self.assertIn("pages: write", wf)
        self.assertIn("id-token: write", wf)
        self.assertIn("persist-credentials: false", wf)
        self.assertIn("scripts/build_pages_site.py", wf)
        uses_refs = re.findall(r"uses:\s*([^\s#]+)", wf)
        self.assertGreaterEqual(len(uses_refs), 4)
        for ref in uses_refs:
            with self.subTest(ref=ref):
                self.assertRegex(ref, r"^[^@]+@[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
