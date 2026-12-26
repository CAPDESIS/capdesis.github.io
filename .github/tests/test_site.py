"""Offline smoke tests run against the actual GitHub Pages files."""

from __future__ import annotations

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


REQUIRED_CSP = frozenset({"default-src 'none'", "base-uri 'none'", "form-action 'none'"})
VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
)
ALL_PAGES = ("index.html", NOT_FOUND, PRODUCT, PRIVACY)


class Page(HTMLParser):
    def __init__(self, name, *, root=ROOT, html=None):
        super().__init__()
        self.urls = []
        self.ids = set()
        self.meta = {}
        self.named = {}
        self.canonicals = []
        self.tags = set()
        self.tag_stack = []
        self.tag_errors = []
        text = html if html is not None else (root / name).read_text(encoding="utf-8")
        self.feed(text)
        self.close()
        if self.tag_stack:
            self.tag_errors.append(f"unclosed tags: {self.tag_stack}")

    def handle_starttag(self, tag, attrs):
        tag_l = tag.lower()
        self.tags.add(tag_l)
        if tag_l not in VOID_TAGS:
            self.tag_stack.append(tag_l)
        fields = dict(attrs)
        if "id" in fields:
            self.ids.add(fields["id"])
        if "http-equiv" in fields:
            self.meta[fields["http-equiv"].lower()] = fields["content"]
        if "name" in fields:
            self.named[fields["name"].lower()] = fields.get("content", "")
        if tag_l == "link" and fields.get("rel", "").lower() == "canonical" and "href" in fields:
            self.canonicals.append(fields["href"])
        for key in ("href", "src"):
            if key in fields:
                self.urls.append(fields[key])
        if "srcset" in fields:
            self.urls.extend(x.split()[0] for x in fields["srcset"].split(","))

    def handle_endtag(self, tag):
        tag_l = tag.lower()
        if tag_l in VOID_TAGS:
            return
        if not self.tag_stack or self.tag_stack[-1] != tag_l:
            self.tag_errors.append(f"unexpected closing tag </{tag_l}> (stack: {self.tag_stack})")
            return
        self.tag_stack.pop()


def validate_static_page(html: str, name: str) -> Page:
    page = Page(name, html=html)
    if page.tag_errors:
        raise ValueError(f"{name}: malformed HTML: {'; '.join(page.tag_errors)}")
    if "title" not in page.tags:
        raise ValueError(f"{name}: missing <title>")
    if "script" in page.tags:
        raise ValueError(f"{name}: forbidden <script> tag")
    csp = page.meta.get("content-security-policy", "")
    directives = {x.strip() for x in csp.split(";") if x.strip()}
    missing = REQUIRED_CSP - directives
    if missing:
        raise ValueError(f"{name}: missing CSP directives: {sorted(missing)}")
    return page


def validate_local_urls(root: Path, name: str, html: str | None = None) -> None:
    resolved_root = root.resolve()
    site_host = urlsplit(SITE).netloc
    page = Page(name, root=resolved_root, html=html)
    for link in page.urls:
        url = urlsplit(urljoin(SITE + name, link))
        if url.scheme != "https":
            raise ValueError(f"{name}: non-https URL {link!r}")
        if url.netloc != site_host:
            continue
        target = (resolved_root / unquote(url.path).lstrip("/")).resolve()
        if not target.is_relative_to(resolved_root):
            raise ValueError(f"{name}: path traversal in URL {link!r}")
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file() or target.stat().st_size == 0:
            raise ValueError(f"{name}: broken or empty local target for {link!r}")
        if url.fragment and unquote(url.fragment) not in Page(target.name, root=target.parent).ids:
            raise ValueError(f"{name}: missing fragment #{url.fragment} in {link!r}")


class Site(unittest.TestCase):
    def test_navigation(self):
        # The legacy Photos Class mirror is retired (#5): every entry point
        # redirects to the canonical product/org sites, noindexed, instead
        # of serving the stale 27 MXN prototype page.
        expected_redirects = {
            "index.html": "https://capdesis.com/",
            PRODUCT: "https://classphotos.com.mx/",
            PRIVACY: "https://classphotos.com.mx/privacy.html",
        }
        for name, target_url in expected_redirects.items():
            with self.subTest(page=name):
                page = Page(name)
                self.assertEqual(page.meta["refresh"], f"0; url={target_url}")
                self.assertEqual(page.canonicals, [target_url])
                self.assertIn(target_url, page.urls)
                self.assertIn("noindex", page.named["robots"])
        not_found = Page(NOT_FOUND)
        self.assertIn("noindex", not_found.named["robots"])
        self.assertNotIn("refresh", not_found.meta)
        self.assertEqual(not_found.canonicals, [])
        self.assertIn("https://capdesis.com/", not_found.urls)
        self.assertIn("https://classphotos.com.mx/", not_found.urls)

    def test_no_stale_classphotos_content(self):
        stale = (
            "27 MXN",
            "1.99 USD",
            "No hay servidor nuestro",
            "No pedimos correo",
        )
        for name in ALL_PAGES:
            text = (ROOT / name).read_text(encoding="utf-8")
            for needle in stale:
                with self.subTest(page=name, needle=needle):
                    self.assertNotIn(needle, text)

    def test_static_pages(self):
        for name in ALL_PAGES:
            with self.subTest(page=name):
                validate_static_page((ROOT / name).read_text(encoding="utf-8"), name)

    def test_local_files_and_fragments(self):
        for name in ALL_PAGES:
            with self.subTest(page=name):
                validate_local_urls(ROOT, name)

    def test_negative_validation_catches_broken_links_csp_and_malformed_html(self):
        base_csp = "default-src 'none'; base-uri 'none'; form-action 'none'"
        good = f"<!DOCTYPE html><html><head><title>ok</title><meta http-equiv='Content-Security-Policy' content=\"{base_csp}\"></head><body><a href='https://capdesis.com/'>ok</a></body></html>"
        validate_static_page(good, "ok.html")

        bad_pages = {
            "missing_title": f"<html><head><meta http-equiv='Content-Security-Policy' content=\"{base_csp}\"></head><body></body></html>",
            "script_tag": f"<html><head><title>x</title><meta http-equiv='Content-Security-Policy' content=\"{base_csp}\"></head><body><script>alert(1)</script></body></html>",
            "missing_csp": "<html><head><title>x</title></head><body></body></html>",
            "weak_csp": "<html><head><title>x</title><meta http-equiv='Content-Security-Policy' content=\"default-src 'none'\"></head><body></body></html>",
            "unclosed_tag": f"<html><head><title>x</title><meta http-equiv='Content-Security-Policy' content=\"{base_csp}\"></head><body><a href='https://capdesis.com/'>broken</body></html>",
            "mismatched_tag": f"<html><head><title>x</title><meta http-equiv='Content-Security-Policy' content=\"{base_csp}\"></head><body><div></p></div></body></html>",
        }
        for label, html in bad_pages.items():
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    validate_static_page(html, f"{label}.html")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            (tmp_root / "target.html").write_text("<html><head><title>t</title></head><body><p id='ok'>hi</p></body></html>", encoding="utf-8")
            bad_links = {
                "broken_href": "<a href='missing.html'>x</a>",
                "broken_img": "<img src='shots/missing.webp'>",
                "broken_fragment": "<a href='target.html#nope'>x</a>",
                "http_link": "<a href='http://capdesis.com/'>x</a>",
                "traversal": "<a href='../escape.html'>x</a>",
            }
            for label, body in bad_links.items():
                with self.subTest(case=label):
                    with self.assertRaises(ValueError):
                        validate_local_urls(tmp_root, "page.html", f"<html><body>{body}</body></html>")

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
            for kept in ALL_PAGES:
                self.assertTrue((out / kept).is_file(), f"missing {kept}")
                validate_static_page((out / kept).read_text(encoding="utf-8"), kept)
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
        self.assertIn("cancel-in-progress: false", wf)
        self.assertIn("scripts/build_pages_site.py", wf)
        uses_refs = re.findall(r"uses:\s*([^\s#]+)", wf)
        self.assertGreaterEqual(len(uses_refs), 4)
        for ref in uses_refs:
            with self.subTest(ref=ref):
                self.assertRegex(ref, r"^[^@]+@[0-9a-f]{40}$")

    def test_pages_check_workflow_hardening(self):
        wf = (ROOT / ".github" / "workflows" / "pages-check.yml").read_text(encoding="utf-8")
        self.assertIn("runs-on: ubuntu-latest", wf)
        self.assertNotIn("self-hosted", wf)
        self.assertIn("contents: read", wf)
        self.assertNotIn("write", wf)
        self.assertIn("persist-credentials: false", wf)
        self.assertIn("fetch-depth: 0", wf)
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", wf)
        self.assertIn("sha256sum -c -", wf)
        self.assertIn("gitleaks", wf)
        self.assertIn("python3 -I .github/tests/test_site.py -v", wf)
        uses_refs = re.findall(r"uses:\s*([^\s#]+)", wf)
        self.assertGreaterEqual(len(uses_refs), 2)
        for ref in uses_refs:
            with self.subTest(ref=ref):
                self.assertRegex(ref, r"^[^@]+@[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
