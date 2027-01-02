# genial-labs-site

Source for [genial-labs.com](https://genial-labs.com) — the consulting site for Ravi Kalia.
Here for the code from a blog article? Start with [the experiment guide](experiments/README.md).

The live site has hand-written HTML pages, one stylesheet, one small script and a blog
built from a separate Quarto project. The Pages workflow builds it all. An article goes
live when it is marked `draft: false` and its date has arrived.

```
index.html              home: the LLM evaluation audit first, then the other services and the work
services/               the seven engagements in full
  evaluation/           the lead offer: LLM evaluation audit
  calibration/          can you trust the model's score?
  causal-inference/     did it work?
diagnostics/            three fixed-scope first steps
ai-startups/ biotech/ industrial/    where each kind of buyer should start
evaluation-checklist/   24 checks as a page, a PDF and Markdown
work/                   case studies, each with what a reader can check
courses/ writing/ about/ contact/ privacy/
linkedin/               landing page for LinkedIn, kept out of search
404.html                shown for any address that does not exist
shared/                 the head, header and footer of every page, the blog included
style.css               hand-written stylesheet
site.js                 visit counts, campaign tags and conversion events
assets/                 logo, favicon, photo, book cover and the social cards in assets/og/
robots.txt sitemap.xml CNAME
blog/                   Quarto sources for /blog/, and the links placed inside articles
experiments/            offline examples and their source data
scripts/                local assembly, checks and the card and PDF maker
tests/                  integration, example and browser tests
NOTES.md                working notes — not deployed
```

Each page holds its own title, description and content. The build adds the shared parts,
the canonical URL, the social tags and the structured data, and drops the comments.
`scripts/pages.py` explains the markers that a page may use. Links and assets start with
`/`, so preview through a local server.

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
[the first article](http://127.0.0.1:8000/blog/posts/evaluate-ai-agents/).
Rebuild after editing and refresh the page. Stop the server with Ctrl+C.
Serve only the assembled directory. Serving the checkout would also expose local files.

```sh
python3 scripts/build_site.py                   # _site/ holds what is live today
python3 scripts/check_posts.py                  # draft, scheduled or included
python3 scripts/check_site.py _preview --drafts
python3 -m experiments.genial_evals fixtures    # verify the three scripted examples
python3 -m unittest discover -s tests -v
python3 scripts/check_browser.py                # optional, needs Playwright and axe-core
python3 scripts/make_assets.py                  # needs Playwright: redraw the cards and the PDF
```

With no article live, `_site/` contains the hand-written pages and no blog.
Read [the measurement guide](docs/measurement.md) for campaign links and goals,
[the architecture notes](docs/blog-architecture.md) for the test environment,
[the experiment guide](experiments/README.md) to reproduce the examples,
[Claude's authoring guide](CLAUDE.md) to start a post, and
[the editorial roadmap](docs/editorial-roadmap.md) to choose a topic.

## Deployment

The local build commands never publish. `.github/workflows/static.yml` runs on every
push to `main`, every day at 14:17 UTC and by manual dispatch. It installs the pinned
Quarto release, runs the offline tests, runs `python3 scripts/build_site.py` and publishes
only `_site/` to GitHub Pages — deliberately **not** the repository root, so `README.md`,
`NOTES.md`, unpublished articles and `.gitignore` are never served. Those steps live in
`.github/actions/build-site/action.yml`. `.github/workflows/checks.yml` runs the same
steps on a pull request with a read-only token, and builds the scheduled articles too. It
uploads and deploys nothing.

### Scheduling an article

An article is published when its front matter says `draft: false` and its `date` is
today or earlier in UTC. To schedule one, set the release date, set `draft: false` and
merge to `main`. The daily run publishes it on the day, with the listing, the RSS feed
and the sitemap. Nothing else needs doing.

- `python3 scripts/check_posts.py` lists each article as draft, scheduled or included.
- `python3 scripts/build_site.py --today 2027-01-12` builds the release for another day.
- To hold an article back, set `draft: true` or move its date, then merge. The same
  change takes a published article down at the next build.
- An article may link only to articles released on or before its own date. The check
  refuses anything else.
- GitHub stops running the schedule after 60 days without activity in the repository.
  Turn it back on in the Actions tab or with `gh workflow enable static.yml`. A push to
  `main` still deploys in the meantime.

### Adding pages and changing Quarto

Copy an existing page, keep its three `shared:` markers, and add its name to `PAGES` in
`scripts/pages.py` and its address to `sitemap.xml`. The build refuses a page that is
missing from either, or that repeats another page's title or description. Then run
`python3 scripts/make_assets.py` for its social card. A new download goes in `DOWNLOADS` in
`scripts/check_site.py`.

After changing a title, a description or the checklist, run `make_assets.py` again. The
tests fail on a pull request if a card or the PDF is older than its source. A release skips
that test, so an old picture can't hold up a scheduled article.

To change the Quarto version, update `QUARTO_VERSION` in `scripts/build_site.py`
together with the version and checksums in the build action.

## External services

| Thing | Where |
|---|---|
| Booking link | Google Calendar appointment schedule "Intro call — Genial Labs" |
| Contact form | Formspree form `xeajqklq` → ravi@genial-labs.com |
| Newsletter | [buttondown.com/kalia](https://buttondown.com/kalia) |
| Analytics | Plausible, the general script with `data-domain="genial-labs.com"`, loaded by `site.js`. It records nothing until the site is added in Plausible again. See [the measurement guide](docs/measurement.md) |

The booking URL is in the shared header and in the body of most pages, with a `utm_content`
value that names the spot, such as `nav`, `hero` or `evaluation-end`. If you rebuild the
appointment schedule in Google Calendar the short link changes.
`grep -rn calendar.app.google --include='*.html' .` lists every copy.

See `NOTES.md` for outstanding content work.
