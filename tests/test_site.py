"""Run real Quarto builds in a disposable copy. The author's files stay untouched."""

from contextlib import redirect_stdout
from dataclasses import replace
from html import unescape
import io
import json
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
sys.path.insert(0, str(ROOT))
from build_site import QUARTO_VERSION, add_calls, connect_service, lighten, name_versions, read_calls
from check_posts import Post, read_post, read_posts
from check_site import DOWNLOADS, PAGES, check_site
from experiments import support_demo
from make_assets import jobs, stale
from pages import SERVICE_PAGES, assemble, json_ld, keep, mark_current, read_checklist, read_shell

# The deployment runs these tests before every release, the daily one included.
pull_request_only = unittest.skipIf(
    os.environ.get("GITHUB_EVENT_NAME") in {"push", "schedule", "workflow_dispatch"},
    "Checked on the pull request. It is not worth holding up a scheduled article.")


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        for name in [*PAGES, *DOWNLOADS, "CNAME", "robots.txt", "sitemap.xml", "site.js", "style.css"]:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, self.root / name)
        for folder in ("assets", "scripts", "shared"):
            shutil.copytree(ROOT / folder, self.root / folder, ignore=shutil.ignore_patterns("__pycache__"))
        # The links placed inside articles name real articles, which the fixture leaves out.
        shutil.copytree(ROOT / "blog", self.root / "blog", ignore=shutil.ignore_patterns(
            "_site", ".quarto", ".gitignore", "posts", "calls-to-action.json"))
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
description: "{title}, a disposable integration test."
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

    def test_no_approved_posts_builds_a_site_without_a_blog(self):
        self.build()
        site = self.root / "_site"
        self.assertFalse((site / "blog").exists())
        for name in ["CNAME", "robots.txt", "sitemap.xml", "site.js", *DOWNLOADS]:
            self.assertEqual((site / name).read_bytes(), (ROOT / name).read_bytes())
        for name in PAGES:
            page = (site / name).read_text()
            # No page promises a blog before there is one, and source notes stay in the source.
            self.assertNotIn('href="/blog/', page, name)
            self.assertNotIn("<!--", page, name)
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
        # Without a card of its own, an article is shared with the general image.
        self.assertIn('content="https://genial-labs.com/assets/og-image.png"', old_html)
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
        # Every page counts visits with the same script, and names the version it was built with.
        for page in (old_html, *((self.root / "_site" / name).read_text() for name in ("blog/index.html", *PAGES))):
            self.assertEqual(len(re.findall(r'<script src="/site\.js\?v=[0-9a-f]{10}" defer></script>', page)), 1)
            self.assertEqual(len(re.findall(r'href="/style\.css\?v=[0-9a-f]{10}"', page)), 1)
        self.assertEqual(len(re.findall(r'href="[./]+/styles/blog\.css\?v=[0-9a-f]{10}"', old_html)), 1)
        source.write_text(source.read_text() + "\n[Broken](https://genial-labs.com/contact/#missing)\n")
        result = self.build(succeeds=False)
        self.assertIn("Broken fragment", result.stderr)
        self.assertEqual((blog / "posts/approved-example/index.html").read_text(), old_html)
        # Links between articles use the address in the sitemap, without Quarto's index.html.
        source.write_text(self.sample("Approved fixture", False) + "\n[Itself](../approved-example/index.qmd#notes)\n"
                          "\n## Notes\n\nA target.\n")
        self.build()
        self.assertRegex((blog / "posts/approved-example/index.html").read_text(),
                         r'<a href="[./]*posts/approved-example/#notes"|<a href="#notes"')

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
            self.assertIn(f'href="/contact/?service=evaluation&amp;via=blog&amp;article={slug}"', page)
            # The block leads to the service's own page. The header keeps its plain links.
            self.assertIn('<a href="/services/evaluation/">Audit</a>', page)
            self.assertIn('<a href="/contact/">Contact</a>', page)
            # A page that gains a link that day is dated that day. The others keep their date.
            stated, built = (dict(re.findall(r"<loc>\S+?com/(\S*?)</loc>\s*<lastmod>([\d-]+)", text))
                             for text in ((ROOT / "sitemap.xml").read_text(), (site / "sitemap.xml").read_text()))
            stated["services/"] = max(stated["services/"], {"first": "2027-01-01", "second": "2027-01-05"}[slug])
            self.assertEqual(built, stated)

    def test_ambiguous_consulting_block_leaves_contact_generic(self):
        block = ('<div class="consulting"><a href="/services/#agents">Build</a>'
                 '<a href="/services/#evaluation">Audit</a><a href="/contact/">Ask</a></div>')
        self.assertEqual(connect_service(block), (block, ""))
        # A service without a page of its own keeps its place on the services page.
        block = block.replace('<a href="/services/#evaluation">Audit</a>', "")
        text, service = connect_service(block, "example")
        self.assertEqual(service, "agents")
        self.assertIn('<a href="/services/#agents">Build</a>', text)
        self.assertIn('<a href="/contact/?service=agents&amp;via=blog&amp;article=example">Ask</a>', text)

    def test_links_inside_articles_go_where_they_say(self):
        text = '<p>One.</p>\n<h2 class="anchored" id="next">Next</h2>\n<p>Two.</p>'
        call = {"before": "next", "text": "Testing it?", "label": "Read & check", "href": "/services/evaluation/"}
        self.assertEqual(add_calls(text, [call]), text.replace(
            "<h2", '<p class="next-step">Testing it? <a href="/services/evaluation/">Read &amp; check</a></p>\n<h2'))
        with self.assertRaisesRegex(ValueError, "Expected one heading #gone, found 0"):
            add_calls(text, [{**call, "before": "gone"}])
        # A renamed section is caught for a scheduled article too, before its release day.
        posts = [Post("example", "Example", "2027-03-05", False, 700, sections=("next",))]
        blog = self.root / "blog"
        (blog / "calls-to-action.json").write_text(json.dumps({"example": [call]}))
        self.assertEqual(read_calls(posts, blog), {"example": [call]})
        (blog / "calls-to-action.json").write_text(json.dumps({"example": [{**call, "before": "gone"}]}))
        with self.assertRaisesRegex(ValueError, "example has no section #gone"):
            read_calls(posts, blog)

    def test_quarto_scripts_wait_for_the_page(self):
        page = ('<script src="../site_libs/clipboard/clipboard.min.js"></script>\n'
                '<script src="../site_libs/quarto-html/popper.min.js"></script>\n'
                '<link href="../site_libs/quarto-html/tippy.css" rel="stylesheet">\n{}'
                '<script>find("a.quarto-xref"); find(\'a[role="doc-biblioref"]\')</script>')
        plain = lighten(page.format("<p>No citations.</p>"))
        self.assertIn('clipboard.min.js" defer></script>', plain)
        self.assertNotIn("popper", plain)
        self.assertNotIn("tippy", plain)
        cited = lighten(page.format('<a role="doc-biblioref">Source</a>'))
        self.assertIn('popper.min.js" defer></script>', cited)
        self.assertIn('media="print" onload="this.media=\'all\'">', cited)

    def test_an_article_names_the_version_of_its_own_files(self):
        folder = self.draft
        (folder / "widget.js").write_text("first")
        text = ('<script src="widget.js" defer></script><script src="../site_libs/x.min.js"></script>'
                '<script src="https://example.com/a.js"></script><link href="/style.css?v=1" rel="stylesheet">')
        first = name_versions(text, folder)
        self.assertRegex(first, r'^<script src="widget\.js\?v=[0-9a-f]{10}" defer></script>')
        self.assertEqual(re.sub(r"(widget\.js)\?v=\w+", r"\1", first), text)
        (folder / "widget.js").write_text("second")
        self.assertNotEqual(name_versions(text, folder), first)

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


class PageSources(unittest.TestCase):
    """The figures, links and files that the hand-written pages rely on."""

    @staticmethod
    def source(name):
        return (ROOT / name).read_text()

    def test_shared_parts_and_release_markers(self):
        self.assertEqual(keep("a<!-- if:blog -->b<!-- end -->c", {"blog"}), "abc")
        self.assertEqual(keep("a<!-- if:blog -->b<!-- end -->c", set()), "ac")
        with self.assertRaisesRegex(ValueError, "Unbalanced"):
            keep("<!-- if:blog -->open", set())
        header = '<a href="/">Name</a> <a href="/services/">All</a> <a href="/services/evaluation/">One</a>'
        self.assertIn('<a href="/services/evaluation/" aria-current="page">', mark_current(header, "/services/evaluation/"))
        self.assertIn('<a href="/services/" aria-current="true">', mark_current(header, "/services/calibration/"))
        self.assertNotIn("aria-current", mark_current(header, "/"))
        self.assertNotIn("</script><", json_ld({"name": "</script><b>"})[:-len("</script>")])
        with self.assertRaisesRegex(ValueError, "add a <title>"):
            assemble("<body></body>", "about/index.html", read_shell(ROOT))

    def test_every_release_marker_names_an_article(self):
        with redirect_stdout(io.StringIO()):
            slugs = {post.slug for post in read_posts(today="2027-01-01")} | {"blog"}
        for name in PAGES:
            for marker in re.findall(r"<!-- if:([a-z0-9-]+) -->", self.source(name)):
                self.assertIn(marker, slugs, name)

    def test_old_addresses_and_anchors_still_work(self):
        """Links that were public before the site was rearranged on 2027-01-02."""
        for name, ids in {
            "index.html": "main services work",
            "services/index.html": "evaluation calibration agents causal scientific fractional workshops",
            "work/index.html": "work-sofi work-gene-therapy work-clustering work-causal work-calibration "
                               "work-ingestion work-sql",
            "courses/index.html": "book courses",
            "writing/index.html": "writing talks newsletter",
            "about/index.html": "main",
            "contact/index.html": "service name email company timeline message entry-point",
        }.items():
            text = self.source(name)
            for anchor in ids.split():
                self.assertEqual(len(re.findall(rf'\bid="{anchor}"', text)), 1, f"{name}#{anchor}")
        self.assertTrue((ROOT / "assets/og-image.png").is_file())

    def test_home_example_matches_the_scripted_runs(self):
        suite = support_demo.demo()
        rows, state, full = {}, 0, 0
        requests = {task.name: task.request for task in support_demo.TASKS}
        for trial in suite.trials:
            result = suite.evaluate(trial, seed=42)
            passed = not result.failures
            state += result.scores["state_only"]
            full += passed
            rows.setdefault(requests[trial.task_id], []).append(
                "pass" if passed else "missed failure" if result.scores["state_only"] else "fail")
        page = self.source("index.html")
        table = re.search(r'<figure class="data runs">.*?</figure>', page, re.S)[0]
        shown = {unescape(row[0]).strip("“”"): re.findall(r'aria-label="([^"]+)"', row[1]) for row in
                 re.findall(r'<tr><th scope="row">(&ldquo;.+?)</th>(.+?)</tr>', table)}
        self.assertEqual(shown, rows)
        self.assertEqual(re.findall(r'<td colspan="5">(\d+) of (\d+) pass</td>', table),
                         [(str(state), str(len(suite.trials))), (str(full), str(len(suite.trials)))])
        self.assertIn(f"<strong>{state} of 20</strong>", page)
        self.assertIn(f"<strong>{full} of 20</strong>", page)
        # The sample finding on the audit page is the last row of the same table.
        finding = self.source("services/evaluation/index.html")
        self.assertIn("&ldquo;Is my cancellation on file?&rdquo;", finding)
        self.assertEqual(rows["Is my cancellation on file?"].count("missed failure"), 2)
        self.assertIn("In 2 of 5 runs the agent sent a second cancellation", finding)

    def test_sums_on_the_service_pages(self):
        calibration = self.source("services/calibration/index.html")
        rows = re.findall(r'data-ratio="(\d+)">(\d+)%', calibration)
        self.assertEqual(len(rows), 4)
        for ratio, shown in rows:
            # Act when p * miss > (1 - p) * false alarm.
            self.assertEqual(round(100 / (1 + int(ratio))), int(shown))
        causal = self.source("services/causal-inference/index.html")
        cells = [tuple(map(int, cell)) for cell in re.findall(r"(\d+)% \((\d+) of (\d+)\)", causal)]
        self.assertEqual(len(cells), 6)
        for shown, good, treated in cells:
            self.assertEqual(round(100 * good / treated), shown)
        small, large, everyone = cells[:2], cells[2:4], cells[4:]
        for arm in (0, 1):
            self.assertEqual(everyone[arm][1:], tuple(a + b for a, b in zip(small[arm][1:], large[arm][1:])))
        # Open surgery wins in both groups and loses overall, which is the point of the table.
        self.assertTrue(small[0][0] > small[1][0] and large[0][0] > large[1][0] and everyone[0][0] < everyone[1][0])
        self.assertEqual(sum(treated for _, _, treated in everyone), 700)
        self.assertIn("about one in three", self.source("ai-startups/index.html"))
        self.assertAlmostEqual(0.9 ** 10, 1 / 3, delta=0.02)

    def test_checklist_is_one_document(self):
        groups = read_checklist(ROOT)
        total = sum(len(items) for _, items in groups)
        self.assertEqual(total, 24)
        for name in (*PAGES, "evaluation-checklist/llm-agent-release-checklist.md", "shared/footer.html"):
            for count in re.findall(r"(\d+) checks\b", self.source(name)):
                self.assertEqual(int(count), total, name)
        calls = json.loads(self.source("blog/calls-to-action.json"))
        promise = calls["agent-evaluation-dataset"][0]["label"]
        self.assertIn("five checks", promise)
        self.assertEqual(len(dict(groups)["2. The cases"]), 5)
        page = assemble(self.source("evaluation-checklist/index.html"), "evaluation-checklist/index.html",
                        read_shell(ROOT))
        self.assertEqual(page.count('<input type="checkbox"'), total)

    @pull_request_only
    def test_cards_and_pdf_are_up_to_date(self):
        with redirect_stdout(io.StringIO()):
            posts = read_posts(today="2027-01-01")
        self.assertEqual(stale(jobs(posts)), [], "Run python3 scripts/make_assets.py")
        self.assertTrue((ROOT / DOWNLOADS[0]).read_bytes().startswith(b"%PDF-"))

    @pull_request_only
    def test_every_article_offers_a_next_step(self):
        with redirect_stdout(io.StringIO()):
            posts = read_posts(today="2027-01-01")
        calls = read_calls(posts)
        for post in posts:
            if not post.draft:
                self.assertTrue(calls.get(post.slug), f"{post.slug}: add a link to blog/calls-to-action.json")

    def test_services_are_described_once(self):
        contact = self.source("contact/index.html")
        for service, (path, _) in SERVICE_PAGES.items():
            self.assertIn(f'<option value="{service}">', contact)
            page = assemble(self.source(path.strip("/") + "/index.html"), path.strip("/") + "/index.html", read_shell(ROOT))
            nodes = json.loads(re.findall(r'<script type="application/ld\+json">(.*?)</script>', page)[-1])["@graph"]
            kinds = {node["@type"]: node for node in nodes}
            self.assertEqual(kinds["Service"]["url"], "https://genial-labs.com" + path)
            self.assertEqual([step["item"] for step in kinds["BreadcrumbList"]["itemListElement"]],
                             ["https://genial-labs.com" + step for step in ("/", "/services/", path)])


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
        for forbidden in ("pull_request_target", "secrets.", "write", "environment:"):
            self.assertNotIn(forbidden, self.checks)
        self.assertEqual(re.findall(r"^\s+run: (.+)$", self.checks, re.M),
                         ["python3 scripts/build_site.py --drafts"])
