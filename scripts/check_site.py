"""Validate the complete local artifact, including links across the /blog/ boundary."""

import argparse
import json
import re
import struct
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

from check_posts import iso_date, read_posts, utc_today
from pages import BASE, PAGES, UNLISTED

# The checklist in the two formats a reader can keep.
DOWNLOADS = [f"evaluation-checklist/llm-agent-release-checklist.{kind}" for kind in ("pdf", "md")]


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Page(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.text = file.read_text()
        self.ids = set()
        self.links = []
        self.canonicals = []
        self.meta = {}
        self.headings = 0
        self.options = {}
        self.select = None
        self.feed(self.text)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            require(attrs["id"] not in self.ids, f"Duplicate id: {attrs['id']}")
            self.ids.add(attrs["id"])
        if tag == "h1":
            self.headings += 1
        if tag == "img":
            require("alt" in attrs, f"Image without alt text: {attrs.get('src')}")
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs["href"])
        if tag == "meta":
            self.meta[attrs.get("property", attrs.get("name"))] = attrs.get("content")
        if tag == "select":
            self.select = attrs.get("name")
        if tag == "option":
            self.options.setdefault(self.select, set()).add(attrs.get("value"))
        for key in ("href", "src", "action", "poster"):
            if key in attrs:
                self.links.append(attrs[key])
        for source in attrs.get("srcset", "").split(","):
            if source.strip():
                self.links.append(source.split()[0])

    @property
    def title(self):
        return re.search(r"<title>(.*?)</title>", self.text, re.S)[1].strip()


def png_size(file):
    header = file.read_bytes()[:24]
    require(header[:8] == b"\x89PNG\r\n\x1a\n", f"Not a PNG: {file.name}")
    return struct.unpack(">II", header[16:24])


def allowed_file(file, allowed_posts):
    name = file.as_posix()
    if name in PAGES + DOWNLOADS + ["CNAME", "style.css", "site.js", "robots.txt", "sitemap.xml"]:
        return True
    if file.parent in (Path("assets"), Path("assets/og")):
        return file.suffix in {".png", ".webp"}
    if file.parent == Path("assets/og/posts"):
        return file.suffix == ".png" and Path("blog/posts") / file.stem in allowed_posts
    if name in ("blog/index.html", "blog/index.xml", "blog/sitemap.xml", "blog/styles/blog.css"):
        return True
    if file.parts[:2] == ("blog", "site_libs"):
        return file.suffix in {".css", ".js", ".woff", ".woff2", ".svg"}
    if file.parent in allowed_posts:
        return file.name in {"index.html", "data.json"} or file.suffix in {
            ".js", ".css", ".svg", ".png", ".webp"
        }
    return False


def page_url(path):
    return BASE + "/" + path.removesuffix("index.html")


def check_links(files, pages):
    checked = 0
    for path, page in pages.items():
        url = page_url(path)
        # The error page answers for every wrong address, so it claims none.
        require(page.canonicals == ([] if path == "404.html" else [url]), f"Wrong canonical in {path}")
        require(page.headings == 1 and "main" in page.ids, f"Missing heading or main in {path}")
        for href in page.links + [page.meta["og:image"]]:
            link = urlsplit(urljoin(url, href))
            if link.hostname != "genial-labs.com":
                continue
            target = unquote(link.path).lstrip("/")
            if link.path.endswith("/"):
                target += "index.html"
            require(target in files, f"Broken link in {path}: {href}")
            require(not link.path.endswith("index.html"), f"Link to a second address for a page in {path}: {href}")
            if link.fragment and target in pages:
                require(unquote(link.fragment) in pages[target].ids,
                        f"Broken fragment in {path}: {href}")
            checked += 1
    return checked


def check_metadata(dest, pages, drafts):
    """Every page says what it is, to a search engine and to anyone who shares it."""
    for path, page in pages.items():
        meta = page.meta
        for key in ("description", "og:title", "og:description", "og:image", "og:image:alt", "twitter:card"):
            require(meta.get(key), f"Missing {key} in {path}")
        require(meta.get("og:url") == page_url(path), f"Wrong social URL in {path}")
        require(png_size(dest / urlsplit(meta["og:image"]).path.lstrip("/")) == (1200, 630),
                f"The social image of {path} is not 1200 by 630")
        hidden = "noindex" in (meta.get("robots") or "")
        require(hidden == (path in UNLISTED or (drafts and path.startswith("blog/"))),
                f"Unexpected indexing setting: {path}")
        require(not re.search(r"<!-- (?:shared|if|end|example)\b", page.text), f"Unfilled marker in {path}")
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page.text, re.S):
            require(json.loads(block).get("@context") == "https://schema.org", f"Structured data in {path}")
    for name in ("title", "description"):
        seen = {}
        for path, page in pages.items():
            value = page.title if name == "title" else page.meta["description"]
            require(value not in seen, f"{path} and {seen.get(value)} share a {name}")
            seen[value] = path


def check_enquiries(pages):
    """A link to the contact form may only ask for a service and a channel the form knows."""
    contact = pages["contact/index.html"]
    channels = set(json.loads(re.search(r"const channels = (\[.*?\]);", contact.text, re.S)[1]))
    for path, page in pages.items():
        for href in page.links:
            link = urlsplit(urljoin(BASE, href))
            query = parse_qs(link.query, keep_blank_values=True)
            if link.hostname == "calendar.app.google":
                require(set(query) == {"utm_source", "utm_medium", "utm_content"}
                        and re.fullmatch(r"[a-z-]+", query["utm_content"][0]), f"Booking link in {path}: {href}")
            if link.netloc == urlsplit(BASE).netloc and link.path == "/contact/" and query:
                require(query["service"][0] in contact.options["service"], f"Unknown service in {path}: {href}")
                require(query["via"][0] in channels, f"Unknown channel in {path}: {href}")


def check_site(dest, posts, drafts):
    folders = {Path("blog/posts") / p.slug for p in posts}
    expected = set(PAGES)
    if posts:
        expected.add("blog/index.html")
        expected.update((folder / "index.html").as_posix() for folder in folders)
    files = set()
    for file in dest.rglob("*"):
        path = file.relative_to(dest)
        require(not file.is_symlink(), f"Symlink in output: {path}")
        if file.is_file():
            require(not any(part.startswith(".") for part in path.parts)
                    and allowed_file(path, folders), f"Unexpected output: {path}")
            files.add(path.as_posix())
    pages = {path: Page(dest / path) for path in files if path.endswith(".html")}
    require(set(pages) == expected, f"Page inventory mismatch: {set(pages) ^ expected}")
    require((dest / "CNAME").read_text().strip() == "genial-labs.com", "CNAME changed")
    check_metadata(dest, pages, drafts)
    checked = check_links(files, pages)
    check_enquiries(pages)

    robots = (dest / "robots.txt").read_text().splitlines()
    for prefix in (["", "blog/"] if posts else [""]):
        name = prefix + "sitemap.xml"
        require(f"Sitemap: {BASE}/{name}" in robots, f"Missing {name} in robots.txt")
        locations = [loc.text for loc in ET.parse(dest / name).iterfind(".//{*}loc")]
        urls = [page_url(path) for path in pages
                if path.startswith("blog/") == bool(prefix) and path not in UNLISTED]
        require(sorted(urls) == sorted(locations), f"Wrong URLs in {name}")

    if posts:
        root = BASE + "/blog/"
        listing = {urljoin(root, link).removesuffix("index.html")
                   for link in pages["blog/index.html"].links}
        feed = ET.parse(dest / "blog/index.xml")
        require(feed.findtext("channel/link") == root, "RSS channel URL changed")
        feed_links = [item.text for item in feed.findall("channel/item/link")]
        expected_links = {root + f"posts/{p.slug}/" for p in posts}
        require(expected_links <= listing, "Article missing from blog index")
        require(set(feed_links) <= expected_links
                and len(feed_links) == len(set(feed_links)) == min(len(posts), 50),
                "RSS includes a missing, duplicate or unexpected article")
        for post in posts:
            page = pages[f"blog/posts/{post.slug}/index.html"]
            flagged = page.meta.get("quarto:status") == "draft"
            require(flagged == post.draft and (drafts or not flagged), f"Draft mismatch: {post.slug}")
            require(page.meta.get("dcterms.date") == post.date, f"Date mismatch: {post.slug}")
    print(f"Checked {len(pages)} pages and {checked} internal references, sitemap(s) and domain.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("--drafts", action="store_true")
    parser.add_argument("--today", metavar="YYYY-MM-DD", type=iso_date, default=utc_today(),
                        help="Check the release as of this date (default: today in UTC)")
    args = parser.parse_args()
    selected = [post for post in read_posts(today=args.today)
                if args.drafts or post.live(args.today)]
    check_site(args.site, selected, args.drafts)
