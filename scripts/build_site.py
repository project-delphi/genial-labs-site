"""Assemble the seven hand-written pages and a self-contained Quarto blog locally."""

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import tempfile
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

from check_posts import BLOG, QUARTO_ENV, ROOT, iso_date, read_posts, utc_today
from check_site import BASE, PAGES, check_site

QUARTO_VERSION = "1.10.20"


def copy(source, target):
    if source.is_symlink():
        raise ValueError(f"Unexpected symlink: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def copy_static(dest):
    for name in (*PAGES, "style.css", "CNAME", "robots.txt", "sitemap.xml"):
        copy(ROOT / name, dest / name)
    for asset in (ROOT / "assets").iterdir():
        if asset.suffix in {".png", ".webp"}:
            copy(asset, dest / "assets" / asset.name)


def render(project, posts, drafts):
    # Quarto discovers resources as well as documents. Exclude unpublished
    # directories before rendering so even a draft's sidecars stay out.
    for name in ("_quarto.yml", "_quarto-review.yml", "index.qmd", "references.bib",
                 "_includes/listing.ejs", "styles/blog.css", "posts/_metadata.yml"):
        copy(BLOG / name, project / name)
    for post in posts:
        folder = BLOG / "posts" / post.slug
        # Quarto writes each source's modification time into the listing. A fresh
        # checkout resets those times, so pin them to the article's date.
        stamp = datetime.datetime.fromisoformat(post.date + "T00:00:00+00:00").timestamp()
        for source in folder.iterdir():
            if source.name in ("index.qmd", "data.json") or source.suffix in {
                ".js", ".css", ".svg", ".png", ".webp", ".bib"
            }:
                target = project / "posts" / post.slug / source.name
                copy(source, target)
                os.utime(target, (stamp, stamp))
    command = ["quarto", "render", ".", "--no-execute"]
    if drafts:
        command.extend(["--profile", "review"])
    subprocess.run(command, cwd=project, env=QUARTO_ENV, check=True)
    return project / "_site"


def replace_once(text, marker, replacement):
    if text.count(marker) != 1:
        raise ValueError(f"Expected one {marker!r}. Check the homepage or Quarto template.")
    return text.replace(marker, replacement, 1)


def analytics(home):
    """Copy the homepage's analytics snippet, so the blog changes with the seven pages."""
    found = re.findall(r'<script async src="https://plausible\.io/[^"]+"></script>\s*'
                       r"<script>.*?</script>", home, re.S)
    if len(found) != int("plausible.io" in home):
        raise ValueError("Expected one analytics snippet. Check the homepage or analytics().")
    return "".join(found)


def connect_service(text: str) -> tuple[str, str]:
    """Carry a single service from a rendered consulting block to its enquiry link."""
    block = re.search(r'<div class="consulting">.*?</div>', text, re.DOTALL)
    if not block:
        return text, ""
    services = set(re.findall(r'href="/services/#([a-z-]+)"', block[0]))
    if len(services) != 1:
        return text, ""
    service = services.pop()
    linked = block[0].replace('href="/contact/"',
                              f'href="/contact/?service={service}&amp;via=blog"')
    return text[:block.start()] + linked + text[block.end():], service


def frame(page, header, footer, tracking, post, drafts):
    """Apply the shared site shell after Quarto has resolved blog-relative paths."""
    text = page.read_text()
    url = BASE + "/blog/" + (f"posts/{post.slug}/" if post else "")
    extra = [
        '<link rel="stylesheet" href="/style.css">',
        '<link rel="icon" type="image/png" href="/assets/favicon.png">',
        '<meta name="theme-color" content="#011d2b">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:type" content="{"article" if post else "website"}">',
    ]
    if drafts:
        extra.append('<meta name="robots" content="noindex,nofollow">')
    if 'property="og:image"' not in text:
        extra.append(f'<meta property="og:image" content="{BASE}/assets/og-image.png">')
        extra.append(f'<meta name="twitter:image" content="{BASE}/assets/og-image.png">')
    if post:
        extra.append('<link rel="alternate" type="application/rss+xml" '
                     'title="Genial Labs Blog" href="/blog/index.xml">')
        data = {
            "@context": "https://schema.org", "@type": "BlogPosting",
            "headline": post.title, "url": url, "inLanguage": "en",
            "author": {"@id": BASE + "/#ravi-kalia", "@type": "Person", "name": "Ravi Kalia"},
        }
        if not post.draft:
            data["datePublished"] = post.date
        extra.append('<script type="application/ld+json">' +
                     json.dumps(data).replace("<", "\\u003c") + "</script>")

    # Only localize navigational links. Canonical and social URLs stay absolute.
    text = text.replace('<a href="' + BASE + '/', '<a href="/')
    service = ""
    if post:
        text, service = connect_service(text)
    text = re.sub(r'(<a href="(?:\./)?posts/[\w-]+/)index\.html"', r'\1"', text)
    # Code can scroll horizontally on phones. Make that possible with a keyboard.
    text = re.sub(r'<pre\b(?![^>]*\btabindex=)', '<pre tabindex="0"', text)
    text = replace_once(text, '<meta charset="utf-8">',
                        '<meta charset="utf-8">\n' + "\n".join(extra))
    back = '<a class="back-link" href="/blog/">← Genial Labs Blog</a>' if post else ""
    opening = f'{header}\n<main id="main" class="blog {"post" if post else "blog-index"}">{back}'
    if tracking:
        text = replace_once(text, "</head>", tracking + "\n</head>")
    text = replace_once(text, "<body>", "<body>\n" + opening)
    text = replace_once(text, "</body>", "</main>\n" + footer + "\n</body>")
    page.write_text(text)
    return service


def integrate(dest, rendered, posts, drafts):
    blog = dest / "blog"
    shutil.copytree(rendered, blog, ignore=shutil.ignore_patterns("robots.txt", "listings.json"))
    home = (dest / "index.html").read_text()
    header = home[home.index('<a class="skip-link"'):home.index('<main id="main">')].strip()
    footer = home[home.index('<footer class="site-footer">'):home.index("</footer>") + len("</footer>")]
    tracking = analytics(home)
    frame(blog / "index.html", header, footer, tracking, None, drafts)
    # Use only the articles in this build. The newest example wins for each service.
    services = dest / "services/index.html"
    cards = services.read_text()
    for post in sorted(posts, key=lambda p: (p.date, p.slug), reverse=True):
        service = frame(blog / "posts" / post.slug / "index.html", header, footer, tracking, post, drafts)
        if service:
            cards = cards.replace(f"<!-- example:{service} -->",
                                  f'<p class="example">Worked example<br>'
                                  f'<a href="/blog/posts/{post.slug}/">{escape(post.title)}</a></p>')
    services.write_text(cards)

    # Generated sitemap entries end in index.html, unlike canonical and RSS URLs.
    # Quarto stamps each entry with a file time, which is the checkout time on a
    # build server. Use the article dates, so a daily rebuild changes nothing.
    sitemap = ET.parse(blog / "sitemap.xml")
    ET.register_namespace("", "http://www.sitemaps.org/schemas/sitemap/0.9")
    dates = {f"{BASE}/blog/posts/{post.slug}/": post.date for post in posts}
    for entry in sitemap.iterfind(".//{*}url"):
        loc = entry.find("{*}loc")
        loc.text = loc.text.removesuffix("index.html")
        entry.find("{*}lastmod").text = dates.get(loc.text, max(dates.values()))
    sitemap.write(blog / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    with (dest / "robots.txt").open("a") as robots:
        robots.write(f"\nSitemap: {BASE}/blog/sitemap.xml\n")

    # Discovery links exist only in an assembled site that has a blog.
    marker = '<ul class="post-list also-list">'
    (dest / "index.html").write_text(replace_once(home, marker, marker + """
                <li>
                    <strong><a href="/blog/">Genial Labs Blog</a></strong>
                    <span>Small experiments in AI reliability, agents and retrieval.</span>
                </li>"""))
    writing = dest / "writing/index.html"
    marker = "<h1>Writing and talks</h1>"
    writing.write_text(replace_once(writing.read_text(), marker, marker + """
            <p>Read the <a href="/blog/">Genial Labs Blog</a> for hands-on experiments
                in AI reliability, or <a href="/blog/index.xml">subscribe via RSS</a>.</p>"""))


def build(drafts=False, today=None):
    version = subprocess.check_output(["quarto", "--version"], text=True, env=QUARTO_ENV).strip()
    if version != QUARTO_VERSION:
        raise ValueError(f"Expected Quarto {QUARTO_VERSION}, found {version}")
    # The release holds the articles marked draft: false whose date has arrived.
    today = today or utc_today()
    posts = [p for p in read_posts(today=today) if drafts or p.live(today)]
    target = ROOT / ("_preview" if drafts else "_site")
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        dest = Path(temp) / "site"
        copy_static(dest)
        if posts:
            rendered = render(Path(temp) / "blog", posts, drafts)
            integrate(dest, rendered, posts, drafts)
        check_site(dest, posts, drafts)
        if target.is_symlink():
            raise ValueError(f"Refusing to replace a symlink: {target}")
        previous = Path(temp) / "previous"
        if target.exists():
            target.rename(previous)
        try:
            dest.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise
    print(f"Built {target.name}/ with {len(posts)} article(s).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drafts", action="store_true",
                        help="Include drafts and scheduled articles in _preview/ only")
    parser.add_argument("--today", metavar="YYYY-MM-DD", type=iso_date,
                        help="Rehearse the release as of this date (default: today in UTC)")
    args = parser.parse_args()
    build(args.drafts, args.today)
