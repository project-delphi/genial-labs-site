"""Assemble the hand-written pages and a self-contained Quarto blog locally."""

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from html import escape, unescape
from pathlib import Path
from xml.etree import ElementTree as ET

from check_posts import BLOG, QUARTO_ENV, ROOT, iso_date, read_posts, utc_today
from check_site import DOWNLOADS, check_site
from pages import (BASE, ORGANIZATION, PAGES, PERSON, SERVICE_PAGES, assemble, breadcrumbs, json_ld,
                   keep, read_shell, replace_once, social, strip_comments, strip_css)

QUARTO_VERSION = "1.10.20"
# Quarto's popups for citations and footnotes. Tabs need the first script.
PREVIEWS = r'(?:tabby\.min|popper\.min|tippy\.umd\.min)\.js|(?:tippy|light-border)\.css'


def copy(source, target):
    if source.is_symlink():
        raise ValueError(f"Unexpected symlink: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def copy_static(dest):
    """Files served as they are in the repository, less the stylesheet's comments."""
    for name in ("CNAME", "robots.txt", "sitemap.xml", "site.js", *DOWNLOADS):
        copy(ROOT / name, dest / name)
    (dest / "style.css").write_text(strip_css((ROOT / "style.css").read_text()))
    for folder in ("assets", "assets/og"):
        for asset in (ROOT / folder).iterdir():
            if asset.suffix in {".png", ".webp"}:
                copy(asset, dest / folder / asset.name)


def write_pages(dest, shell, live=frozenset(), examples=None):
    for name in PAGES:
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(assemble((ROOT / name).read_text(), name, shell, live, examples, ROOT))


def date_sitemap(dest, posts):
    """A page that gains a link on the day an article goes live has changed that day."""
    dates = {post.slug: post.date for post in posts}

    def newest(entry):
        page = (dest / entry[2] / "index.html").read_text()
        linked = re.findall(r'href="/blog/posts/([a-z0-9-]+)/"', page)
        return entry[1] + max([entry[3], *(dates[slug] for slug in linked if slug in dates)])

    file = dest / "sitemap.xml"
    file.write_text(re.sub(rf"(<loc>{BASE}/(\S*?)</loc>\s*<lastmod>)([\d-]+)", newest, file.read_text()))


def read_calls(posts, blog=BLOG):
    """Read the links placed inside articles, and check those of the articles given.

    A build checks the articles it holds, so an edit to a later one can't hold up a release.
    The tests check every article."""
    source = blog / "calls-to-action.json"
    calls = json.loads(source.read_text()) if source.exists() else {}
    sections = {post.slug: post.sections for post in posts}
    for slug in calls.keys() & sections.keys():
        for call in calls[slug]:
            if call["before"] not in sections[slug]:
                raise ValueError(f"{source.name}: {slug} has no section #{call['before']}")
    return calls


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


def connect_service(text: str, slug: str = "") -> tuple[str, str]:
    """Point a consulting block at its service's own page and at a prepared enquiry."""
    block = re.search(r'<div class="consulting">.*?</div>', text, re.DOTALL)
    if not block:
        return text, ""
    services = set(re.findall(r'href="/services/#([a-z-]+)"', block[0]))
    if len(services) != 1:
        return text, ""
    service = services.pop()
    source = "via=blog" + (f"&amp;article={slug}" if slug else "")
    linked = block[0].replace('href="/contact/"', f'href="/contact/?service={service}&amp;{source}"')
    if service in SERVICE_PAGES:
        linked = linked.replace(f'href="/services/#{service}"', f'href="{SERVICE_PAGES[service][0]}"')
    return text[:block.start()] + linked + text[block.end():], service


def add_calls(text, calls):
    """Place each link at the end of the section it follows from, before the next heading."""
    for call in calls:
        heading = re.findall(rf'<h2 [^>]*\bid="{re.escape(call["before"])}"', text)
        if len(heading) != 1:
            raise ValueError(f"Expected one heading #{call['before']}, found {len(heading)}")
        text = text.replace(heading[0], f'<p class="next-step">{escape(call["text"], quote=False)} '
                            f'<a href="{escape(call["href"])}">{escape(call["label"], quote=False)}</a></p>\n'
                            + heading[0], 1)
    return text


def lighten(text):
    """Stop Quarto's scripts from holding up the page. What they do stays the same."""
    # Quarto's inline script names all of these on every page, so look at the markup alone.
    markup = re.sub(r"<script\b.*?</script>", "", text, flags=re.S)
    if re.search(r'role="doc-(?:biblioref|noteref)"|quarto-xref|panel-tabset', markup):
        # The popups open on hover, long after the page has drawn.
        styles = r"""<link href="\1" rel="stylesheet" media="print" onload="this.media='all'">"""
    else:
        styles = ""
        text = re.sub(rf'<script src="[^"]*/(?:{PREVIEWS})"></script>\n?', "", text)
    text = re.sub(rf'<link href="([^"]*/(?:{PREVIEWS}))" rel="stylesheet">', styles, text)
    # Quarto starts them on DOMContentLoaded, which waits for deferred scripts.
    return re.sub(r'(<script src="[^"]*site_libs/[^"]+")(></script>)', r"\1 defer\2", text)


def name_versions(text, folder):
    """Name the exact blog stylesheet, figure script and figure styles, as read_shell does.

    Quarto's minified libraries change only with Quarto."""
    def stamp(found):
        digest = hashlib.sha256((folder / found[2]).read_bytes()).hexdigest()[:10]
        return f'{found[1]}{found[2]}?v={digest}"'
    return re.sub(r'(<(?:link|script)\b[^>]*?\b(?:href|src)=")((?!https?:|/)[^"?]*(?<!min)\.(?:css|js))"',
                  stamp, text)


def frame(page, shell, post, drafts, live, calls=()):
    """Apply the shared site shell after Quarto has resolved blog-relative paths."""
    text = page.read_text()
    path = "/blog/" + (f"posts/{post.slug}/" if post else "")
    url = BASE + path
    title = post.title if post else "Genial Labs Blog"
    description = unescape(re.search(r'<meta name="description" content="([^"]*)"', text)[1])
    image = f"/assets/og/posts/{post.slug}.png" if post else "/assets/og/blog.png"
    if not (ROOT / image.lstrip("/")).is_file():
        image = "/assets/og-image.png"
    extra = [strip_comments(shell.head)]
    if drafts:
        extra.append('<meta name="robots" content="noindex,nofollow">')
    # Quarto writes the title and description tags. The rest is the same as on every page.
    written = ("og:title", "og:description", "og:site_name", "twitter:card")
    extra += [line for line in social(url, title, description, image, f"{title}. Genial Labs Blog.",
                                      "article" if post else "website").splitlines()
              if not any(f'"{name}"' in line for name in written)]
    trail = [("Home", "/"), ("Blog", "/blog/")]
    blog = {"@type": "Blog", "@id": BASE + "/blog/#blog", "name": "Genial Labs Blog", "url": BASE + "/blog/"}
    if post:
        extra.append('<link rel="alternate" type="application/rss+xml" '
                     'title="Genial Labs Blog" href="/blog/index.xml">')
        trail.append((post.title, path))
        data = {"@type": "BlogPosting", "headline": post.title, "description": description,
                "url": url, "mainEntityOfPage": url, "image": BASE + image, "inLanguage": "en",
                "keywords": list(post.categories), "author": PERSON, "isPartOf": blog,
                "publisher": {**ORGANIZATION, "logo": BASE + "/assets/logo-512.png"}}
        if not post.draft:
            data["datePublished"] = post.date
    else:
        data = {**blog, "description": description, "inLanguage": "en", "publisher": ORGANIZATION}
    extra.append(json_ld(data, breadcrumbs(trail)))

    # Only localize navigational links. Canonical and social URLs stay absolute.
    text = text.replace('<a href="' + BASE + '/', '<a href="/')
    service = ""
    if post:
        text, service = connect_service(text, post.slug)
        text = add_calls(text, calls)
    text = re.sub(r'(<a href="[./]*posts/[\w-]+/)index\.html(?=["#?])', r"\1", text)
    # Code can scroll horizontally on phones. Make that possible with a keyboard.
    text = re.sub(r'<pre\b(?![^>]*\btabindex=)', '<pre tabindex="0"', text)
    # A reference whose link is a bare address reads better without "https colon slash slash".
    text = re.sub(r'(<a href="https?://[^"]+"[^>]*>)https?://([^<]+</a>)', r"\1\2", text)
    text = name_versions(lighten(text), page.parent)
    text = replace_once(text, '<meta charset="utf-8">',
                        '<meta charset="utf-8">\n' + "\n".join(extra))
    back = '<a class="back-link" href="/blog/">← Genial Labs Blog</a>' if post else ""
    header, footer = (strip_comments(keep(part, live)) for part in (shell.header, shell.footer))
    text = replace_once(text, "<body>", f'<body>\n{header}\n<main id="main" class="blog '
                        f'{"post" if post else "blog-index"}">{back}')
    text = replace_once(text, "</body>", "</main>\n" + footer + "\n</body>")
    page.write_text(text)
    return service


def integrate(dest, rendered, posts, drafts, shell, calls):
    """Add the blog, and return the newest worked example for each service."""
    blog = dest / "blog"
    shutil.copytree(rendered, blog, ignore=shutil.ignore_patterns("robots.txt", "listings.json"))
    live = {"blog"} | {post.slug for post in posts}
    frame(blog / "index.html", shell, None, drafts, live)
    examples = {}
    for post in sorted(posts, key=lambda p: (p.date, p.slug)):
        service = frame(blog / "posts" / post.slug / "index.html", shell, post, drafts, live,
                        calls.get(post.slug, ()))
        if service:
            examples[service] = (f'<p class="example">Worked example<br>'
                                 f'<a href="/blog/posts/{post.slug}/">{escape(post.title)}</a></p>')
        card = ROOT / "assets/og/posts" / f"{post.slug}.png"
        if card.is_file():
            copy(card, dest / "assets/og/posts" / card.name)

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
    return live, examples


def build(drafts=False, today=None):
    version = subprocess.check_output(["quarto", "--version"], text=True, env=QUARTO_ENV).strip()
    if version != QUARTO_VERSION:
        raise ValueError(f"Expected Quarto {QUARTO_VERSION}, found {version}")
    # The release holds the articles marked draft: false whose date has arrived.
    today = today or utc_today()
    posts = [p for p in read_posts(today=today) if drafts or p.live(today)]
    calls = read_calls(posts)
    shell = read_shell(ROOT)
    target = ROOT / ("_preview" if drafts else "_site")
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        dest = Path(temp) / "site"
        copy_static(dest)
        live, examples = frozenset(), {}
        if posts:
            rendered = render(Path(temp) / "blog", posts, drafts)
            live, examples = integrate(dest, rendered, posts, drafts, shell, calls)
        write_pages(dest, shell, live, examples)
        date_sitemap(dest, posts)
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
