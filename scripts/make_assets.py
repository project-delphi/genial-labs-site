"""Make the social cards, the square logo and the checklist PDF. Run this after changing a
title, a description or the checklist. Only files that are out of date are drawn again.

Each file is drawn from HTML built here. assets/generated.json records a hash of that HTML, so
--check can tell that a card or the PDF is out of date without opening a browser.
"""

import argparse
import base64
import hashlib
import json
import re
import subprocess
from html import escape, unescape
from pathlib import Path

from check_posts import read_posts
from pages import CHECKLIST, PAGES, card_key, read_checklist

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "assets/generated.json"
LOGO = "assets/logo-512.png"
FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'


def card(title, text, label, logo):
    size = 68 if len(title) < 42 else 58 if len(title) < 62 else 50
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>{escape(title)}</title><style>
body {{ margin: 0; width: 1200px; height: 630px; box-sizing: border-box; padding: 72px 84px 64px;
    display: flex; flex-direction: column; background: #011d2b; color: #c3c9cd; font-family: {FONT};
    border-left: 14px solid #29a482; }}
/* The logo file has a dark square behind it, which this blends away. */
.brand img {{ mix-blend-mode: lighten; }}
.brand {{ display: flex; align-items: center; gap: 20px; color: #eef3f5; font-size: 30px; font-weight: 700; }}
h1 {{ margin: auto 0 26px; color: #eef3f5; font-size: {size}px; line-height: 1.12; letter-spacing: -0.025em;
    text-wrap: balance; }}
p {{ margin: 0; font-size: 30px; line-height: 1.42; text-wrap: pretty; }}
footer {{ margin-top: auto; color: #4fd6a8; font-size: 26px; font-weight: 600; }}
</style><div class="brand"><img src="data:image/png;base64,{logo}" alt="" width="75" height="52">{escape(label)}</div>
<h1>{escape(title)}</h1><p>{escape(text)}</p><footer>genial-labs.com</footer></html>"""


def mark(logo):
    """The logo file is wider than it is tall. Search engines want a square of 112px or more."""
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Genial Labs</title><style>
body {{ margin: 0; height: 512px; display: grid; place-items: center; background: rgb(0 23 39); }}
img {{ display: block; }}
</style><img src="data:image/png;base64,{logo}" alt="" width="379" height="262"></html>"""


def inline(text):
    text = escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\((https://[^)]+)\)", r'<a href="\2">\1</a>', text)
    return re.sub(r'(?<!")(https://[^\s<]+)', r'<a href="\1">\1</a>', text)


def sheet(markdown):
    """Lay out the checklist for paper. It uses only the Markdown that the file contains."""
    body = []
    for block in re.split(r"\n\n+", markdown.strip()):
        if block.startswith("#"):
            level = len(block) - len(block.lstrip("#"))
            body.append(f"<h{level}>{inline(block.lstrip('# '))}</h{level}>")
        elif block.startswith("- "):
            kind = ' class="checks"' if block.startswith("- [ ]") else ""
            items = [item.removeprefix("- ").removeprefix("[ ] ") for item in re.split(r"\n(?=- )", block)]
            body.append(f"<ul{kind}>" + "".join(f"<li>{inline(item)}</li>" for item in items) + "</ul>")
        else:
            body.append(f"<p>{inline(' '.join(block.split()))}</p>")
    title = re.search(r"^# (.+)$", markdown, re.M)[1]
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>{escape(title)}</title><style>
body {{ margin: 0; color: #16242c; font: 10pt/1.42 {FONT}; }}
h1 {{ font-size: 22pt; line-height: 1.15; margin: 0 0 6pt; color: #011d2b; }}
h2 {{ font-size: 13pt; margin: 12pt 0 3pt; color: #0b5f4b; break-after: avoid; }}
p {{ margin: 0 0 7pt; }}
a {{ color: #0b5f4b; }}
ul {{ margin: 0; padding-left: 13pt; }}
li {{ margin: 0 0 3pt; break-inside: avoid; }}
.checks {{ list-style: none; padding: 0; }}
.checks li {{ position: relative; padding: 4.5pt 0 4.5pt 22pt; margin: 0; border-bottom: 0.5pt solid #c9d5da; }}
.checks li::before {{ content: ""; position: absolute; left: 0; top: 6pt; width: 10pt; height: 10pt;
    border: 1pt solid #16242c; border-radius: 2pt; }}
</style><main>{''.join(body)}</main></html>"""


def head(name):
    text = (ROOT / name).read_text()
    title = re.search(r"<title>(.*?)</title>", text, re.S)[1]
    description = re.search(r'<meta name="description"\s+content="([^"]*)"', text)[1]
    title, description = (" ".join(unescape(part).split()) for part in (title, description))
    return title.removesuffix(" | Genial Labs"), description


def jobs(posts):
    """Return {output path: HTML}."""
    logo = base64.b64encode((ROOT / "assets/brain_logo.png").read_bytes()).decode()
    made = {f"assets/og/{card_key(name)}.png": card(*head(name), "Genial Labs", logo)
            for name in PAGES if name != "404.html"}
    source = (ROOT / "blog/index.qmd").read_text()
    made[LOGO] = mark(logo)
    made["assets/og/blog.png"] = card("Genial Labs Blog", re.search(r'^description: "(.+)"$', source, re.M)[1],
                                      "Genial Labs", logo)
    for post in posts:
        made[f"assets/og/posts/{post.slug}.png"] = card(post.title, post.description, "Genial Labs Blog", logo)
    markdown = (ROOT / CHECKLIST).read_text()
    read_checklist(ROOT)
    made[CHECKLIST.replace(".md", ".pdf")] = sheet(markdown.replace("utm_content=md", "utm_content=pdf"))
    return made


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def stale(made):
    """Generated files that no longer match their source. An article with no card yet uses the
    general one, so a missing article card is not an error."""
    recorded = json.loads((ROOT / MANIFEST).read_text()) if (ROOT / MANIFEST).exists() else {}
    return sorted(name for name, html in made.items()
                  if (recorded.get(name) != digest(html) or not (ROOT / name).is_file())
                  and not (name.startswith("assets/og/posts/") and name not in recorded)
                  ) + sorted(set(recorded) - set(made))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Say what is out of date and change nothing")
    args = parser.parse_args()
    made = jobs(read_posts())
    if args.check:
        old = stale(made)
        raise SystemExit("Out of date: " + ", ".join(old) if old else None)
    recorded = json.loads((ROOT / MANIFEST).read_text()) if (ROOT / MANIFEST).exists() else {}
    old = {name: html for name, html in made.items()
           if recorded.get(name) != digest(html) or not (ROOT / name).is_file()}
    for name in old:
        (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
    request = [{"path": str(ROOT / name), "html": html, "size": [512, 512] if name == LOGO else [1200, 630]}
               for name, html in old.items()]
    if request:
        subprocess.run(["node", ROOT / "scripts/render.cjs"], input=json.dumps(request), text=True, check=True)
    for name in set(recorded) - set(made):
        (ROOT / name).unlink(missing_ok=True)
    (ROOT / MANIFEST).write_text(json.dumps({name: digest(html) for name, html in sorted(made.items())},
                                            indent=4) + "\n")
    print(f"Made {len(old)} of {len(made)} files.")
