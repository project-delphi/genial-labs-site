# genial-labs-site

Source for [genial-labs.com](https://genial-labs.com) — the consulting site for Ravi Kalia.

The live site has seven hand-written HTML pages and one stylesheet. A separate
Quarto project adds a blog. The Pages workflow builds both and publishes only
the articles marked `draft: false`. Until one is approved, it publishes the
seven pages with no blog.

```
index.html            home: the short pitch, with a photo, the services and three pieces of work
services/index.html   the six engagements in full
work/index.html       case studies
courses/index.html    free book, courses and team workshops
writing/index.html    selected posts, talks, open source, newsletter form
about/index.html      background and work history
contact/index.html    booking link and contact form
style.css             hand-written stylesheet
assets/               logo, favicon, photo, Open Graph card, book cover
robots.txt            crawler policy
sitemap.xml           one entry per page
CNAME                 genial-labs.com
blog/                 Quarto sources for /blog/
experiments/          offline examples and their source data
scripts/              local assembly and checks
tests/                integration, example and browser tests
NOTES.md              working notes — not deployed
```

The seven consulting pages repeat the `<head>`, header and footer. Change one,
change all seven. The assembled blog takes its navigation and footer from the
homepage. Links and assets start with `/`, so preview through a local server.

The site was one page until December 2026. A short script in `index.html` sends old links
such as `/#contact` on to the page that now holds that section.

## Local preview

Run these commands from the repository root with Quarto 1.10.20 and Python 3.9+
using the standard library. If this checkout has a virtual environment, use
`.venv/bin/python` in place of `python3`.

```sh
python3 scripts/build_site.py --drafts
python3 -m http.server 8000 --bind 127.0.0.1 --directory _preview
```

Open [the blog](http://127.0.0.1:8000/blog/) or
[the first draft](http://127.0.0.1:8000/blog/posts/evaluate-ai-agents/).
Rebuild after editing and refresh the page. Stop the server with Ctrl+C.
Serve only the assembled directory. Serving the checkout would also expose local files.

```sh
python3 scripts/build_site.py                   # _site/ excludes drafts
python3 scripts/check_site.py _preview --drafts
python3 -m experiments.genial_evals fixtures    # verify the three scripted examples
python3 -m unittest discover -s tests -v
python3 scripts/check_browser.py                # optional, needs Playwright and axe-core
```

With no approved articles, `_site/` contains the original seven pages and no blog.
Read [the architecture notes](docs/blog-architecture.md) for the test environment,
[the experiment guide](experiments/README.md) to reproduce the examples,
[Claude's authoring guide](CLAUDE.md) to start a post, and
[the editorial roadmap](docs/editorial-roadmap.md) to choose a topic.

## Deployment

The local build commands never publish. `.github/workflows/static.yml` runs on every
push to `main` or by manual dispatch. It installs the pinned Quarto release, runs the
offline tests, runs `python3 scripts/build_site.py` and publishes only `_site/` to GitHub
Pages — deliberately **not** the repository root, so `README.md`, `NOTES.md`, draft
articles and `.gitignore` are never served. Those steps live in
`.github/actions/build-site/action.yml`. `.github/workflows/checks.yml` runs the same
steps on a pull request with a read-only token. It uploads and deploys nothing.

An article is published only when its front matter says `draft: false`. If you add a
new top-level file or page folder, add it to `copy_static` in `scripts/build_site.py` and
to the inventory in `scripts/check_site.py`, or the build will reject or omit it. Add a
new page to `sitemap.xml` as well, so that search engines find it. To change the Quarto
version, update `QUARTO_VERSION` in `scripts/build_site.py` together with the version
and checksums in the build action.

## External services

| Thing | Where |
|---|---|
| Booking link | Google Calendar appointment schedule "Intro call — Genial Labs" |
| Contact form | Formspree form `xeajqklq` → ravi@genial-labs.com |
| Newsletter | [buttondown.com/kalia](https://buttondown.com/kalia) |
| Analytics | Plausible, per-site script `/js/pa-r79QP5jHw7O4InoilgaQ0.js` (no `data-domain` — the domain is baked into the file) |

The booking URL is in the header of every page and once or twice in the body, with a
`utm_content` value that names the spot: `nav`, `hero`, `midpage`, `services`, `work`,
`workshops`, `writing`, `about`, `contact`. If you rebuild the appointment schedule in Google Calendar
the short link changes. `grep -rn calendar.app.google --include=index.html .` lists every
copy.

See `NOTES.md` for outstanding content work.
