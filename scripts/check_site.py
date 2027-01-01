"""Validate the complete local artifact, including links across the /blog/ boundary."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

from check_posts import iso_date, read_posts, utc_today

BASE = "https://genial-labs.com"
PAGES = ["index.html"] + [f"{name}/index.html" for name in
                          ("about", "contact", "courses", "services", "work", "writing")]


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Page(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.ids = set()
        self.links = []
        self.canonicals = []
        self.meta = {}
        self.headings = 0
        self.feed(file.read_text())
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            require(attrs["id"] not in self.ids, f"Duplicate id: {attrs['id']}")
            self.ids.add(attrs["id"])
        if tag == "h1":
            self.headings += 1
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs["href"])
        if tag == "meta":
            self.meta[attrs.get("property", attrs.get("name"))] = attrs.get("content")
        for key in ("href", "src", "action", "poster"):
            if key in attrs:
                self.links.append(attrs[key])


def allowed_file(file, allowed_posts):
    name = file.as_posix()
    if name in PAGES + ["CNAME", "style.css", "robots.txt", "sitemap.xml"]:
        return True
    if file.parent == Path("assets"):
        return file.suffix in {".png", ".webp"}
    if name in ("blog/index.html", "blog/index.xml", "blog/sitemap.xml", "blog/styles/blog.css"):
        return True
    if file.parts[:2] == ("blog", "site_libs"):
        return file.suffix in {".css", ".js", ".woff", ".woff2", ".svg"}
    if file.parent in allowed_posts:
        return file.name in {"index.html", "data.json"} or file.suffix in {
            ".js", ".css", ".svg", ".png", ".webp"
        }
    return False


def check_links(files, pages):
    checked = 0
    for path, page in pages.items():
        url = BASE + "/" + path.removesuffix("index.html")
        require(page.canonicals == [url], f"Wrong canonical in {path}")
        require(page.headings == 1 and "main" in page.ids, f"Missing heading or main in {path}")
        if path.startswith("blog/"):
            require(page.meta.get("og:url") == url and page.meta.get("description"),
                    f"Missing social URL or description in {path}")
            page.links.append(page.meta["og:image"])
        for href in page.links:
            link = urlsplit(urljoin(url, href))
            if link.hostname != "genial-labs.com":
                continue
            target = unquote(link.path).lstrip("/")
            if link.path.endswith("/"):
                target += "index.html"
            require(target in files, f"Broken link in {path}: {href}")
            if link.fragment and target in pages:
                require(unquote(link.fragment) in pages[target].ids,
                        f"Broken fragment in {path}: {href}")
            checked += 1
    return checked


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
    checked = check_links(files, pages)

    robots = (dest / "robots.txt").read_text().splitlines()
    for prefix in (["", "blog/"] if posts else [""]):
        name = prefix + "sitemap.xml"
        require(f"Sitemap: {BASE}/{name}" in robots, f"Missing {name} in robots.txt")
        locations = [loc.text for loc in ET.parse(dest / name).iterfind(".//{*}loc")]
        urls = [page.canonicals[0] for path, page in pages.items()
                if path.startswith("blog/") == bool(prefix)]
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
            require(("noindex" in page.meta.get("robots", "")) == drafts,
                    f"Unexpected indexing setting: {post.slug}")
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
