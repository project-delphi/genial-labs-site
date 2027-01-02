"""The hand-written pages and the parts they share.

A page source holds its own title, description, main content and any structured data
that belongs to it alone. The build adds the rest from shared/, so the header, footer,
analytics and social tags are written once. Comments stay in the source.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from html import escape, unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://genial-labs.com"

# Every hand-written page. sitemap.xml lists the same pages, less the unlisted ones.
PAGES = ["index.html"] + [f"{name}/index.html" for name in (
    "services", "services/evaluation", "services/calibration", "services/causal-inference",
    "diagnostics", "ai-startups", "biotech", "industrial", "evaluation-checklist",
    "work", "courses", "writing", "about", "contact", "privacy", "linkedin")] + ["404.html"]
# Kept out of search: a campaign page that repeats the audit page, and the error page.
UNLISTED = {"linkedin/index.html", "404.html"}
# The release checklist. The web page, the download and the PDF are made from this file.
CHECKLIST = "evaluation-checklist/llm-agent-release-checklist.md"

# The key is the value used in the contact form. A service with a page of its own is
# linked there from every article, and described in that page's structured data.
SERVICE_PAGES = {
    "evaluation": ("/services/evaluation/", "LLM evaluation audit"),
    "calibration": ("/services/calibration/", "Model calibration review"),
    "causal": ("/services/causal-inference/", "Causal inference and measurement"),
}

ORGANIZATION = {"@type": "Organization", "@id": BASE + "/#genial-labs",
                "name": "Genial Labs", "url": BASE + "/"}
PERSON = {"@type": "Person", "@id": BASE + "/#ravi-kalia",
          "name": "Ravi Kalia", "url": BASE + "/about/"}


@dataclass(frozen=True)
class Shell:
    head: str
    header: str
    footer: str


def page_path(name):
    return "/" + name.removesuffix("index.html")


def card_key(name):
    """The social image for a page: services/evaluation/index.html -> services-evaluation."""
    folder = name.removesuffix(".html").removesuffix("index").strip("/")
    return folder.replace("/", "-") or "home"


def replace_once(text, marker, replacement):
    if text.count(marker) != 1:
        raise ValueError(f"Expected one {marker!r}. Check the page or the Quarto template.")
    return text.replace(marker, replacement, 1)


def strip_comments(text):
    return re.sub(r"[ \t]*<!--.*?-->[ \t]*\n?", "", text, flags=re.S)


def strip_css(text):
    """Comments and indentation are for the source. A phone need not download them."""
    lines = (line.strip() for line in re.sub(r"/\*.*?\*/", "", text, flags=re.S).splitlines())
    return "\n".join(line for line in lines if line) + "\n"


def read_shell(root=ROOT):
    """Read shared/. Each page names the exact stylesheet and script it was built with,
    because GitHub Pages lets a browser keep either one for ten minutes."""
    head, header, footer = ((root / "shared" / f"{part}.html").read_text().rstrip()
                            for part in ("head", "header", "footer"))
    for asset in ("style.css", "site.js"):
        digest = hashlib.sha256((root / asset).read_bytes()).hexdigest()[:10]
        head = replace_once(head, f'"/{asset}"', f'"/{asset}?v={digest}"')
    return Shell(head, header, footer)


def keep(text, live):
    """Resolve <!-- if:NAME -->...<!-- end --> against what this build contains.

    NAME is "blog" or an article's slug, so a page can point to a scheduled article and
    the link appears on the day that article does.
    """
    text = re.sub(r"<!-- if:([a-z0-9-]+) -->(.*?)<!-- end -->",
                  lambda found: found[2] if found[1] in live else "", text, flags=re.S)
    if "<!-- if:" in text or "<!-- end -->" in text:
        raise ValueError("Unbalanced <!-- if:... --> and <!-- end --> markers")
    return text


def read_checklist(root=ROOT):
    """Return the checklist's groups: (heading, [(what to do, why), ...])."""
    text = (root / CHECKLIST).read_text()
    groups = [(heading, re.findall(r"^- \[ \] \*\*(.+?)\*\* (.+)$", items, re.M))
              for heading, items in re.findall(r"^## (.+)\n\n((?:- \[ \] .+\n)+)", text, re.M)]
    if sum(len(items) for _, items in groups) != text.count("- [ ]"):
        raise ValueError(f"{CHECKLIST}: write every check as '- [ ] **What to do.** Why.'")
    return groups


def checklist_html(groups):
    """Tick boxes that work without a script. autocomplete="off" stops a browser keeping them."""
    lines = []
    for heading, items in groups:
        lines += [f"<h2>{escape(heading, quote=False)}</h2>", '<ul class="checklist">']
        lines += [f'<li><label><input type="checkbox" autocomplete="off"> <span><strong>'
                  f"{escape(action, quote=False)}</strong> {escape(reason, quote=False)}</span></label></li>"
                  for action, reason in items]
        lines.append("</ul>")
    return "\n".join(lines)


def social(url, title, description, image, alt, kind="website"):
    """Open Graph and card tags. Sites that read only Twitter tags fall back to these."""
    tags = [("property", "og:title", title), ("property", "og:description", description),
            ("property", "og:image", BASE + image), ("property", "og:image:width", "1200"),
            ("property", "og:image:height", "630"), ("property", "og:image:alt", alt),
            ("property", "og:url", url), ("property", "og:site_name", "Genial Labs"),
            ("property", "og:type", kind), ("name", "twitter:card", "summary_large_image")]
    return "\n".join(f'    <meta {key}="{name}" content="{escape(value)}">'
                     for key, name, value in tags)


def json_ld(*nodes):
    data = {"@context": "https://schema.org", "@graph": list(nodes)}
    return ('<script type="application/ld+json">'
            + json.dumps(data, ensure_ascii=False).replace("<", "\\u003c") + "</script>")


def breadcrumbs(trail):
    """trail: (name, path) pairs, ending with the page itself."""
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": n, "name": name, "item": BASE + path}
        for n, (name, path) in enumerate(trail, 1)]}


def mark_current(header, path):
    """Say which section a visitor is in. An exact match is the page itself."""
    links = [link for link in re.findall(r'<a href="(/[^"#?]*)">', header) if link != "/"]
    section = max((link for link in links if path.startswith(link)), key=len, default=None)
    if section is None:
        return header
    state = "page" if section == path else "true"
    return replace_once(header, f'<a href="{section}">', f'<a href="{section}" aria-current="{state}">')


def assemble(source, name, shell, live=frozenset(), examples=None, root=ROOT):
    """Return the finished page for one source file."""
    text = keep(source, live)
    title = re.search(r"<title>(.*?)</title>", text, re.S)
    description = re.search(r'<meta name="description"\s+content="([^"]*)"', text)
    if not title or not description:
        raise ValueError(f"{name}: add a <title> and a meta description")
    title, description = (" ".join(unescape(found[1]).split()) for found in (title, description))
    path = page_path(name)
    url = BASE + path

    head = []
    if name != "404.html":
        head.append(f'    <link rel="canonical" href="{url}">')
    image = f"/assets/og/{card_key(name)}.png"
    if not (root / image.lstrip("/")).is_file():
        image = "/assets/og-image.png"
    short = title.removesuffix(" | Genial Labs")
    head.append(social(url, short, description, image, f"{short}. Genial Labs."))
    head.append(shell.head)
    text = replace_once(text, "<!-- shared:head -->", "\n".join(head).strip())
    text = replace_once(text, "<!-- shared:header -->", mark_current(keep(shell.header, live), path))
    text = replace_once(text, "<!-- shared:footer -->", keep(shell.footer, live))

    for service, example in (examples or {}).items():
        text = text.replace(f"<!-- example:{service} -->", example)
    if "<!-- checklist -->" in text:
        text = replace_once(text, "<!-- checklist -->", checklist_html(read_checklist(root)))

    nodes = []
    trail = re.search(r'<nav class="crumbs".*?</nav>', text, re.S)
    if trail:
        steps = re.findall(r'<a href="([^"]+)">(.*?)</a>', trail[0])
        here = re.search(r'<span aria-current="page">(.*?)</span>', trail[0])
        nodes.append(breadcrumbs([(unescape(label), link) for link, label in steps]
                                 + [(unescape(here[1]), path)]))
    for link, label in SERVICE_PAGES.values():
        if link == path:
            nodes.append({"@type": "Service", "@id": url + "#service", "name": label,
                          "serviceType": label, "description": description, "url": url,
                          "areaServed": "Worldwide", "provider": ORGANIZATION})
    if nodes:
        text = replace_once(text, "</body>", json_ld(*nodes) + "\n</body>")
    return strip_comments(text)
