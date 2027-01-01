"""Run real Quarto builds in a disposable copy. The author's files stay untouched."""

from contextlib import redirect_stdout
from dataclasses import replace
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_site import QUARTO_VERSION, connect_service, copy_static
from check_posts import Post, read_post, read_posts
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
    def sample(title, draft, date="2026-12-30"):
        return f"""---
title: "{title}"
description: "A disposable integration test."
date: "{date}"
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
        # The sitemap and listing are dated by article. Rebuilding on another day from
        # a fresh checkout, which resets every file time, changes no file.
        self.assertEqual(re.findall(r"<lastmod>(.*?)</lastmod>", (blog / "sitemap.xml").read_text()),
                         ["2026-12-30", "2026-12-30"])
        first = {file.relative_to(blog): file.read_bytes() for file in blog.rglob("*") if file.is_file()}
        for file in (self.root / "blog").rglob("*"):
            os.utime(file, (1_900_000_000, 1_900_000_000))
        self.build("--today", "2027-06-01")
        self.assertEqual({file.relative_to(blog): file.read_bytes()
                          for file in blog.rglob("*") if file.is_file()}, first)
        # Blog pages count visits with the same script as the seven pages.
        tag = re.search(r'<script async src="https://plausible\.io/[^"]+"></script>',
                        (ROOT / "index.html").read_text())[0]
        for page in (old_html, (blog / "index.html").read_text()):
            self.assertEqual(page.count(tag), 1)
            self.assertEqual(page.count("plausible.init()"), 1)
        source.write_text(source.read_text() + "\n[Broken](https://genial-labs.com/contact/#missing)\n")
        result = self.build(succeeds=False)
        self.assertIn("Broken fragment", result.stderr)
        self.assertEqual((blog / "posts/approved-example/index.html").read_text(), old_html)

    def test_service_examples_follow_release_and_keep_contact_context(self):
        for slug, date, draft in [("first", "2027-01-01", False), ("second", "2027-01-05", False),
                                  ("private", "2027-01-06", True)]:
            folder = self.draft.parent / slug
            folder.mkdir()
            body = self.sample(f"Example & {slug}", draft, date) + """
::: {.consulting}
[Audit](https://genial-labs.com/services/#evaluation)
[Discuss](https://genial-labs.com/contact/)
:::
"""
            (folder / "index.qmd").write_text(body)
            (folder / "data.json").write_text("[]")
        site = self.root / "_site"
        for date, slug in [("2027-01-02", "first"), ("2027-01-07", "second")]:
            self.build("--today", date)
            cards = (site / "services/index.html").read_text()
            self.assertEqual(cards.count('class="example"'), 1)
            self.assertIn(f'href="/blog/posts/{slug}/">Example &amp; {slug}</a>', cards)
            page = (site / f"blog/posts/{slug}/index.html").read_text()
            self.assertIn('href="/contact/?service=evaluation&amp;via=blog"', page)
            self.assertIn('href="/contact/">Contact</a>', page)

    def test_ambiguous_consulting_block_leaves_contact_generic(self):
        block = ('<div class="consulting"><a href="/services/#agents">Build</a>'
                 '<a href="/services/#evaluation">Audit</a><a href="/contact/">Ask</a></div>')
        self.assertEqual(connect_service(block), (block, ""))

    def test_approved_article_waits_for_its_date(self):
        article = self.draft.parent / "scheduled-example"
        article.mkdir()
        (article / "index.qmd").write_text(self.sample("Scheduled fixture", False, "2027-03-05"))
        (article / "data.json").write_text('["SCHEDULED_PAYLOAD"]')
        result = self.build("--today", "2027-03-04")
        self.assertIn("scheduled-example · scheduled for 2027-03-05", result.stdout)
        self.assertIn("Built _site/ with 0 article(s).", result.stdout)
        site = self.root / "_site"
        self.assertFalse((site / "blog").exists())
        for file in site.rglob("*"):
            if file.is_file():
                for marker in (b"scheduled-example", b"Scheduled fixture", b"SCHEDULED_PAYLOAD"):
                    self.assertNotIn(marker, file.read_bytes(), file)
        # The review build shows it before its date. The release adds it on the day.
        self.build("--drafts", "--today", "2027-03-04")
        self.assertIn("Scheduled fixture", (self.root / "_preview/blog/index.xml").read_text())
        result = self.build("--today", "2027-03-05")
        self.assertIn("scheduled-example · included", result.stdout)
        page = (site / "blog/posts/scheduled-example/index.html").read_text()
        self.assertIn('"datePublished": "2027-03-05"', page)
        self.assertNotIn("noindex", page)
        self.assertFalse((site / "blog/posts/hidden-example").exists())
        self.build("--today", "5 March 2027", succeeds=False)

    def test_release_date_and_link_order(self):
        post = Post("example", "Example", "2027-03-05", False, 700)
        self.assertEqual([post.live(day) for day in ("2027-03-04", "2027-03-05", "2027-03-06")],
                         [False, True, True])
        self.assertFalse(replace(post, draft=True).live("2027-03-06"))

        def read(today="2027-03-10"):
            with redirect_stdout(io.StringIO()) as printed:
                posts = read_posts(self.root / "blog", today)
            return posts, printed.getvalue()

        earlier, later = (self.draft.parent / name for name in ("earlier-example", "later-example"))
        for folder, date in ((earlier, "2027-03-01"), (later, "2027-03-05")):
            folder.mkdir()
            (folder / "index.qmd").write_text(self.sample(folder.name, False, date))
        link = "\nSee [the other article](../{}/index.qmd#notes).\n"
        (later / "index.qmd").write_text((later / "index.qmd").read_text() + link.format("earlier-example"))
        posts, printed = read("2027-03-02")
        self.assertEqual({p.slug: p.links for p in posts}["later-example"], ("earlier-example",))
        self.assertIn("earlier-example · included", printed)
        self.assertIn("later-example · scheduled for 2027-03-05", printed)
        self.assertIn("hidden-example · draft", printed)
        # A link to an article released later would be broken on the day between them.
        source = earlier / "index.qmd"
        plain = source.read_text()
        source.write_text(plain + link.format("later-example"))
        with self.assertRaisesRegex(ValueError, "links to later-example, which is not released by 2027-03-01"):
            read()
        source.write_text(plain + link.format("hidden-example"))
        with self.assertRaisesRegex(ValueError, "links to hidden-example, which is not released"):
            read()
        source.write_text(plain + link.format("missing-example"))
        with self.assertRaisesRegex(ValueError, "links to a missing article, missing-example"):
            read()
        # A draft may link anywhere that exists. It is checked again when approved.
        source.write_text(plain.replace("draft: false", "draft: true") + link.format("hidden-example"))
        (later / "index.qmd").write_text(self.sample("later-example", False, "2027-03-05"))
        read()
        source.write_text(plain.replace('"2027-03-01"', '"March 1, 2027"'))
        with self.assertRaisesRegex(ValueError, "index.qmd: write the date as YYYY-MM-DD, not 'March 1, 2027'"):
            read()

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

    def test_flagship_states_its_own_word_limit(self):
        source = self.draft / "index.qmd"
        template = source.read_text()

        def write(limit, words=0):
            source.write_text(template.replace("draft: true", f"draft: true\nword-limit: {limit}")
                              + "word " * words)

        write(1600, words=1500)
        self.assertEqual(read_post(source).limit, 1600)
        write(1400, words=1500)
        with self.assertRaisesRegex(ValueError, "exceeds the 1,400-word limit"):
            read_post(source)
        # The key only raises the limit. It cannot restate it, lower it or switch it off.
        for bad in ("1000", "600", "none", '"1,600"'):
            write(bad)
            with self.assertRaisesRegex(ValueError, "word-limit must be a whole number above 1,000"):
                read_post(source)


class ReleaseWiring(unittest.TestCase):
    """Pages publishes the checked _site/ from the pinned build. Pull requests publish nothing."""

    def setUp(self):
        github = ROOT / ".github"
        self.action = (github / "actions/build-site/action.yml").read_text()
        self.deploy = (github / "workflows/static.yml").read_text()
        self.checks = (github / "workflows/checks.yml").read_text()

    @staticmethod
    def uses(text):
        return re.findall(r"^\s+uses: (\S+)$", text, re.M)

    def test_build_action_pins_quarto_and_excludes_drafts(self):
        self.assertIn(f"version={QUARTO_VERSION}\n", self.action)
        self.assertEqual(len(set(re.findall(r"sha256=([0-9a-f]{64}) ;;", self.action))), 2)
        self.assertIn("sha256sum --check --strict", self.action)
        self.assertEqual(self.uses(self.action), [])
        runs = re.findall(r"^\s+(?:run: )?(python3 .+)$", self.action, re.M)
        self.assertEqual(runs, ["python3 -m experiments.genial_evals fixtures",
                                "python3 -m unittest discover -s tests -v",
                                "python3 scripts/build_site.py"])

    def test_deployment_keeps_its_settings_and_uploads_only_the_site(self):
        self.assertEqual(self.uses(self.deploy), [
            "actions/checkout@v4", "./.github/actions/build-site", "actions/configure-pages@v5",
            "actions/upload-pages-artifact@v3", "actions/deploy-pages@v4"])
        for setting in ('  push:\n    branches: ["main"]\n', "\n  workflow_dispatch:\n",
                        '  schedule:\n    - cron: "17 14 * * *"\n',
                        "permissions:\n  contents: read\n  pages: write\n  id-token: write\n",
                        'concurrency:\n  group: "pages"\n  cancel-in-progress: false\n',
                        "environment:\n      name: github-pages\n",
                        "with:\n          path: '_site'\n"):
            self.assertIn(setting, self.deploy)
        self.assertNotIn("pull_request", self.deploy)
        self.assertNotIn("run:", self.deploy)

    def test_pull_request_check_is_read_only(self):
        self.assertEqual(self.uses(self.checks), ["actions/checkout@v4", "./.github/actions/build-site"])
        self.assertIn("on:\n  pull_request:\n\n", self.checks)
        self.assertIn("permissions:\n  contents: read\n\n", self.checks)
        for forbidden in ("pull_request_target", "secrets.", "write", "environment:", "run:"):
            self.assertNotIn(forbidden, self.checks)
