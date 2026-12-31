"""Check an author's source using the Pandoc bundled with Quarto."""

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


@dataclass(frozen=True)
class Post:
    slug: str
    title: str
    date: str
    draft: bool
    words: int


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
    date = prose(meta["date"])
    datetime.date.fromisoformat(date)
    body = []
    for block in doc["blocks"]:
        if block["t"] == "Header" and prose(block).strip().lower() == "references":
            break
        body.append(block)
    count = len(re.findall(r"\b[\w]+(?:[’'-]\w+)*\b", prose(body)))
    if count > 1000:
        raise ValueError(f"{source}: {count} prose words exceeds the 1,000-word limit")
    return Post(slug, prose(meta["title"]), date, meta["draft"]["c"], count)


def read_posts(blog=BLOG):
    posts = []
    for source in sorted(blog.glob("posts/*/index.qmd")):
        if source.parent.is_symlink() or source.is_symlink():
            raise ValueError(f"Unexpected symlink in article path: {source}")
        post = read_post(source)
        note = "" if 600 <= post.words <= 900 else " (target 600–900)"
        print(f"{post.slug} · {'draft' if post.draft else 'included'} · {post.words} words{note}", flush=True)
        posts.append(post)
    return posts


if __name__ == "__main__":
    read_posts()
