# How the Genial Labs blog fits the consulting site

## Scope and baseline

The blog was built on the branch `feat/quarto-blog-prototype`, which starts at
`df352f5`, the last deployment of the seven-page site. That branch leaves the
seven HTML files, root CSS, assets, domain, sitemap and crawler policy unchanged
in source. It changes the Pages workflow, described under
[release wiring](#release-wiring-schedule-and-rollback). No deployment step runs
during local assembly.

Keep the existing Synthetic Musings archive and feed at their current URLs.
Moving that archive would require its own redirect, licensing and canonical URL
plan. The new blog covers decisions a startup team faces when shipping AI.

## Decisions

| Choice | Why it matters |
|---|---|
| A nested Quarto website in `blog/` | A full conversion would put every consulting page and legacy redirect at risk. A second repository would need coordinated deployments. |
| One final directory at the domain root | The existing site uses root-relative assets. Serving a blog-only directory cannot exercise its links back to the rest of the site. |
| Quarto 1.10.20 with `theme: none` | The existing stylesheet owns the palette, type, header and footer. Blog rules are scoped to articles and listings. The version pin makes changes to generated markup reviewable. |
| One source for the site's navigation | The assembler reads the wordmark, skip link, six navigation links, booking URL and footer from the homepage. The narrow header is already sized for six links. |
| A separate render for review | A review feed can contain drafts and scheduled articles. The default render never receives their folders. A failed check leaves the previous complete output in place. |
| A release date in each article | `draft: false` records approval and `date` sets the day. A daily build publishes what is due, so a launch needs no further push and the schedule is reviewed with the article. |
| Static HTML, native MathML and optional local JavaScript | Reading an article, following citations and understanding the example work without an inference service. The widget has a text fallback. |
| One offline runner for four articles | Rescoring identical support traces isolates a grader change. Scoring a subset of the same tasks isolates a change in case mix. Holding answers fixed while varying the policy text isolates evidence checks. Every exercise works without model access. |
| Separate fixture export and site assembly | The [exporter](../experiments/genial_evals/fixtures.py) regenerates article JSON from fictional examples only. The site reads the reviewed JSON. No run logs, credentials or inference code enter the rendered site. |

## From source to output

Run `python3 scripts/build_site.py --drafts` from the root for a private review,
or omit `--drafts` to rehearse a release. The script requires Quarto 1.10.20 and
Python 3.9 or newer. It uses `sys.executable` for Quarto's Python selection.

1. `scripts/check_posts.py` reads each article through Quarto's Pandoc. The
   metadata must include a title, description, date, category list and explicit
   Boolean `draft`. It reports the prose count and rejects more than 1,000 words.
   A flagship that Ravi assigns at a longer length states its own higher limit as
   `word-limit` in its front matter, where a review can see it.
   It lists each article as draft, scheduled or included. It rejects an approved
   article that links to one released later.
2. `scripts/build_site.py` copies the seven pages, domain files, stylesheet and
   supported assets into a temporary directory. It stages the Quarto project
   there with only the selected article folders. The review build selects all
   articles and adds `--profile review`. The ordinary build selects only
   `draft: false` articles whose date is today or earlier in UTC. Pass
   `--today YYYY-MM-DD` to build another day's release. With zero selected
   articles it skips the blog entirely.
3. The script runs `quarto render . --no-execute` on the staged project. Quarto
   writes its own `_site/` inside that project. A full render refreshes the
   listing, feed and sitemap together. Quarto's intermediate files never enter Git.
4. Assembly copies rendered files under `blog/` in the final site. Only then
   does it insert the shared shell, favicon, root CSS and the analytics snippet
   from the homepage. Quarto would otherwise interpret some leading slashes
   relative to the blog. A changed shell or unexpected Quarto template should
   prompt a review of `frame` and `integrate`.
5. When the blog exists, the assembled homepage and Writing page gain links to
   it. The root sitemap keeps its original seven entries. The assembler advertises
   both sitemaps in the root crawler policy and normalizes blog sitemap URLs to
   the same trailing-slash form as canonical and RSS links.
6. `scripts/check_site.py` checks the file inventory, internal links, target IDs,
   canonical URLs, social images, feed, sitemaps, dates and draft status before
   replacing the output directory.

| Local directory | Intended use |
|---|---|
| `_preview/` | Loopback-only editorial review. Blog pages carry `noindex,nofollow`. The feed and sitemap include draft and scheduled material. Never upload it. |
| `_site/` | What the Pages workflow would publish today. `--today` rehearses another day. |
| `blog/_site/` | Possible output of a manual Quarto render. It lacks the integrated shell and checks. The assembler ignores it. |

The two final directories are disposable. Edit the sources and rebuild. A draft
flag controls site assembly only. **Anyone with access to Git history can read
committed drafts.** Keep confidential material, access tokens, model weights and
raw customer logs outside this public repository.

## Verification

```sh
quarto --version
python3 -m experiments.genial_evals fixtures
python3 scripts/build_site.py
python3 scripts/build_site.py --drafts
python3 scripts/check_site.py _site
python3 scripts/check_site.py _preview --drafts
python3 -m unittest discover -s tests -v
```

The integration tests render disposable examples with mixed approval states and
a release date in the future. They break a link deliberately and verify the
last good build survives. The
[offline tests](../tests/test_evals.py) cover checkpoint recovery, grading,
paired resampling and evidence checks. See the [experiment guide](../experiments/README.md)
for the data definitions. Quarto never executes article code. Tests run the
reviewed Python examples from each article, including the three consecutive
blocks in article 2. They compare the printed output with the values displayed
beside each call and the article 4 table with the scripted runs. Review changes
to these snippets before running tests on a machine with access to private data.
The [landscape tests](../tests/test_tabular_landscape.py) hold that article’s
simulation, tables, prose and chart to the same numbers. They cannot tell
whether a quoted leaderboard figure is still current.

### Optional browser tests

The test dependencies are pinned in `tests/package.json` and never shipped.
If Playwright, its Chromium binary and axe-core are already available, run
`python3 scripts/check_browser.py`. Node also accepts existing modules through
`NODE_PATH`. On a new development machine with Node and npm, one-time setup is

```sh
npm install --prefix tests --no-package-lock
tests/node_modules/.bin/playwright install chromium
```

The browser script starts a temporary server on the loopback interface and
closes it on exit. It tests 320, 390, 768 and 1440 pixel widths, checks the
header, legacy campaign redirects, newsletter and booking paths, keyboard
navigation, all four no-JavaScript fallbacks, the article 4 table and the four
test sets in the landscape article. At desktop width it checks all 40 support grading combinations and all 18
retrieval cases against their fixtures. It runs axe at the narrowest and
widest sizes. Set `QA_SCREENSHOTS=.quarto/qa` for local screenshots.
Manually inspect long equations, narrow screens, focus order and screen reader
output before release. Automated checks cover only part of accessibility.

External requests are blocked during the browser tests. They do not submit
forms or prove appointment availability, newsletter delivery or analytics.
The Plausible script returned 404 when the blog launched and Formspree
delivery needs owner verification. Both are open items in `NOTES.md`.

## Release wiring, schedule and rollback

`.github/workflows/static.yml` runs on a push to `main`, every day at 14:17 UTC
and on manual dispatch. It keeps the `github-pages` environment, its
permissions and its concurrency group. Its assembly step calls
`.github/actions/build-site/action.yml`. That action downloads the Quarto
1.10.20 archive for the runner's processor, checks the SHA-256 published with
the release and unpacks it. It then runs the fixture check, the offline tests
and `python3 scripts/build_site.py`. The workflow uploads only `_site/`.
`.github/workflows/checks.yml` runs the same action for a pull request with a
read-only token. It never uploads or deploys.
[The wiring tests](../tests/test_site.py) hold these settings in place.

### How an article goes live

The release holds the articles marked `draft: false` whose `date` is today or
earlier in UTC. `draft: false` records Ravi's approval. The date is the day the
article appears. Once both are merged to `main`, the daily run publishes the
article on its date with the listing, the feed and the sitemap. GitHub may
delay or drop a scheduled run. The next day's run makes it up.

Until its date, a scheduled article's folder never reaches Quarto, so nothing
from it is in `_site/`. Its source is public in Git, like any committed draft.
An approved article may link only to articles released on or before its own
date. `scripts/check_posts.py` refuses anything else, so the pull request check
fails long before the release day.

The first live article adds `/blog/`, a link on the homepage and the Writing
page, and the blog sitemap in the crawler policy. The other five pages, the
stylesheet, the images and `CNAME` stay byte for byte the same as the source.
Both forms and the legacy redirect script are unchanged. No DNS change is
needed. With no live article, `_site/` holds the seven pages and no blog.

To hold an article back, set `draft: true` or move its date and merge. The same
change takes a published article down at the next build. GitHub stops running
schedules in a public repository after 60 days without activity. Turn the
workflow back on in the Actions tab. A push to `main` still deploys meanwhile.

### Rehearsal

Build any day's release locally. Nothing is uploaded.

```sh
python3 scripts/check_posts.py --today 2027-01-08
python3 scripts/build_site.py --today 2027-01-08
python3 scripts/check_site.py _site --today 2027-01-08
```

With Docker and [act](https://github.com/nektos/act), the pull request check
runs the same steps on Linux. Give it no token or secret.

```sh
act pull_request -W .github/workflows/checks.yml
```

### Rollback

A failed build never deploys, so the previous site stays up. If a release
causes a regression, revert the commit on `main` through a pull request. The
push rebuilds and redeploys. Then verify the original routes, forms, legacy
redirects, assets and domain. Nothing in this guide authorizes a push or
deployment. Ravi approves each one.
