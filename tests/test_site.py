"""Run real Quarto builds in a disposable copy. The author's files stay untouched."""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_site import copy_static
from check_posts import read_post
from check_site import PAGES, check_site


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        copy_static(self.root)
        shutil.copytree(ROOT / "scripts", self.root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "blog", self.root / "blog",
                        ignore=shutil.ignore_patterns("_site", ".quarto", ".gitignore", "posts"))
        posts = self.root / "blog/posts"
        posts.mkdir()
        shutil.copy2(ROOT / "blog/posts/_metadata.yml", posts)
        self.draft = posts / "hidden-example"
        self.draft.mkdir()
        (self.draft / "index.qmd").write_text(self.sample("Unpublished fixture", True))
        (self.draft / "data.json").write_text('["DRAFT_PAYLOAD"]')

    @staticmethod
    def sample(title, draft):
        return f"""---
title: "{title}"
description: "A disposable integration test."
date: "2026-12-30"
categories: [Testing]
draft: {str(draft).lower()}
resources: [data.json]
---

A short test of the [services link](https://genial-labs.com/services/#evaluation).
"""

    def build(self, *args, succeeds=True):
        result = subprocess.run([sys.executable, "scripts/build_site.py", *args],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, succeeds, result.stdout + result.stderr)
        return result

    def test_no_approved_posts_preserves_site_and_rejects_leaks(self):
        self.build()
        site = self.root / "_site"
        self.assertFalse((site / "blog").exists())
        for name in [*PAGES, "style.css", "CNAME", "robots.txt", "sitemap.xml"]:
            self.assertEqual((site / name).read_bytes(), (ROOT / name).read_bytes())
        (site / "NOTES.md").write_text("Example excluded file")
        with self.assertRaisesRegex(ValueError, "Unexpected output"):
            check_site(site, [], False)

    def test_mixed_visibility_and_failed_build(self):
        article = self.draft.parent / "approved-example"
        article.mkdir()
        source = article / "index.qmd"
        source.write_text(self.sample("Approved fixture", False))
        (article / "data.json").write_text("[]")
        (article / "scratch.jsonl").write_text("EXCLUDED")
        self.build("--drafts")
        preview = self.root / "_preview/blog"
        self.assertTrue((preview / "posts/hidden-example/data.json").is_file())
        self.assertIn("Unpublished fixture", (preview / "index.xml").read_text())
        self.build()
        blog = self.root / "_site/blog"
        self.assertFalse((blog / "posts/hidden-example").exists())
        self.assertFalse((blog / "posts/approved-example/scratch.jsonl").exists())
        for file in blog.rglob("*"):
            if file.is_file():
                for marker in (b"hidden-example", b"Unpublished fixture", b"DRAFT_PAYLOAD"):
                    self.assertNotIn(marker, file.read_bytes(), file)
        self.assertTrue((preview / "posts/hidden-example/index.html").exists())
        old_html = (blog / "posts/approved-example/index.html").read_text()
        self.assertIn('"datePublished": "2026-12-30"', old_html)
        self.assertIn('href="/services/#evaluation"', old_html)
        source.write_text(source.read_text() + "\n[Broken](https://genial-labs.com/contact/#missing)\n")
        result = self.build(succeeds=False)
        self.assertIn("Broken fragment", result.stderr)
        self.assertEqual((blog / "posts/approved-example/index.html").read_text(), old_html)

    def test_bad_citation_fails_review(self):
        source = self.draft / "index.qmd"
        source.write_text(source.read_text() + "\nAn unknown source [@never-published].\n")
        result = self.build("--drafts", succeeds=False)
        self.assertIn("never-published", result.stderr)

    def test_explicit_draft_and_prose_limit(self):
        source = self.draft / "index.qmd"
        template = source.read_text()
        source.write_text(template.replace("draft: true", 'draft: "false"'))
        with self.assertRaisesRegex(ValueError, "specify draft"):
            read_post(source)
        long_text = "word " * 1001
        source.write_text(template + long_text)
        with self.assertRaisesRegex(ValueError, "1,000-word limit"):
            read_post(source)
        source.write_text(template + "\n```python\n" + long_text + "\n```\n\n"
                          + "$$" + long_text.strip() + "$$\n\n## References\n\n" + long_text)
        self.assertLess(read_post(source).words, 20)
