"""Check an author's source using the Pandoc bundled with Quarto."""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOG = ROOT / "blog"
QUARTO_ENV = {**os.environ, "QUARTO_PYTHON": sys.executable}
# The limit for every article. A flagship that Ravi assigns at a longer length states
# its own higher limit as `word-limit` in its front matter, where a review can see it.
WORD_LIMIT = 1000


@dataclass(frozen=True)
class Post:
    slug: str
    title: str
    date: str
    draft: bool
    words: int
    links: tuple = ()
    limit: int = WORD_LIMIT
    categories: tuple = ()
    sections: tuple = ()
    description: str = ""

    def live(self, today):
        """Approved, and its date has arrived. ISO dates sort as text."""
        return not self.draft and self.date <= today


def utc_today():
    """The release date. The Pages workflow runs on UTC, so every build uses it."""
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def iso_date(text):
    """Dates are compared as text, so accept only the one spelling that sorts."""
    try:
        canonical = datetime.date.fromisoformat(text).isoformat() == text
    except ValueError:
        canonical = False
    if not canonical:
        raise ValueError(f"write the date as YYYY-MM-DD, not {text!r}")
    return text


def prose(node):
    """Read visible text, skipping metadata, math, code, raw HTML and citations."""
    if isinstance(node, list):
        return "".join(prose(child) for child in node)
    if not isinstance(node, dict):
        return ""
    tag, content = node.get("t"), node.get("c")
    if tag == "Str":
        return content
    if tag in ("Code", "CodeBlock", "RawBlock", "RawInline", "Math", "Cite"):
        return " "
    if tag in ("Space", "SoftBreak", "LineBreak"):
        return " "
    if tag in ("Link", "Image"):
        return prose(content[1])
    return prose(content) + (" " if tag in ("Header", "Para", "Plain") else "")


def targets(node):
    """Every Markdown link target, in document order."""
    if isinstance(node, list):
        for child in node:
            yield from targets(child)
    elif isinstance(node, dict):
        if node.get("t") == "Link":
            yield node["c"][2][0]
        yield from targets(node.get("c"))


def read_post(source):
    slug = source.parent.name
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError(f"{source}: use a lowercase, hyphenated slug")
    doc = json.loads(subprocess.check_output(
        ["quarto", "pandoc", "-f", "markdown", "-t", "json", source],
        env=QUARTO_ENV,
    ))
    meta = doc["meta"]
    for key in ("title", "date", "description", "categories"):
        if not prose(meta.get(key)).strip():
            raise ValueError(f"{source}: missing {key}")
    if meta.get("draft", {}).get("t") != "MetaBool":
        raise ValueError(f"{source}: specify draft: true or draft: false explicitly")
    if meta["categories"]["t"] != "MetaList":
        raise ValueError(f"{source}: categories must be a list")
    try:
        date = iso_date(prose(meta["date"]))
    except ValueError as error:
        raise ValueError(f"{source}: {error}") from None
    body = []
    for block in doc["blocks"]:
        if block["t"] == "Header" and prose(block).strip().lower() == "references":
            break
        body.append(block)
    count = len(re.findall(r"\b[\w]+(?:[’'-]\w+)*\b", prose(body)))
    limit = WORD_LIMIT
    if "word-limit" in meta:
        stated = prose(meta["word-limit"]).strip()
        if not stated.isdigit() or int(stated) <= WORD_LIMIT:
            raise ValueError(f"{source}: word-limit must be a whole number above {WORD_LIMIT:,}")
        limit = int(stated)
    if count > limit:
        raise ValueError(f"{source}: {count} prose words exceeds the {limit:,}-word limit")
    siblings = (re.fullmatch(r"\.\./([^/#]+)/(?:index\.qmd)?(?:#.*)?", link)
                for link in targets(doc["blocks"]))
    linked = tuple(dict.fromkeys(match[1] for match in siblings if match))
    sections = tuple(block["c"][1][0] for block in doc["blocks"]
                     if block["t"] == "Header" and block["c"][0] == 2)
    categories = tuple(prose(item).strip() for item in meta["categories"]["c"])
    return Post(slug, prose(meta["title"]), date, meta["draft"]["c"], count, linked, limit,
                categories, sections, " ".join(prose(meta["description"]).split()))


def read_posts(blog=BLOG, today=None):
    """Read every article and say whether the release as of `today` includes it."""
    today = today or utc_today()
    posts = []
    for source in sorted(blog.glob("posts/*/index.qmd")):
        if source.parent.is_symlink() or source.is_symlink():
            raise ValueError(f"Unexpected symlink in article path: {source}")
        post = read_post(source)
        status = ("draft" if post.draft else "included" if post.live(today)
                  else f"scheduled for {post.date}")
        note = (f" (limit {post.limit:,})" if post.limit != WORD_LIMIT
                else "" if 600 <= post.words <= 900 else " (target 600–900)")
        print(f"{post.slug} · {status} · {post.words} words{note}", flush=True)
        posts.append(post)
    # An approved article goes live on its own date. Everything it links to
    # must be live by then, or that day's release would hold a broken link.
    by_slug = {post.slug: post for post in posts}
    for post in posts:
        for slug in post.links:
            target = by_slug.get(slug)
            if target is None:
                raise ValueError(f"{post.slug}: links to a missing article, {slug}")
            if not post.draft and (target.draft or target.date > post.date):
                raise ValueError(f"{post.slug}: links to {slug}, which is not released by {post.date}")
    return posts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--today", metavar="YYYY-MM-DD", type=iso_date,
                        help="Show the release as of this date (default: today in UTC)")
    read_posts(today=parser.parse_args().today)
