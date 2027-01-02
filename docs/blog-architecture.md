# How the Genial Labs blog fits the consulting site

## Scope and baseline

The blog launched on January 1, 2027 beside a site of seven hand-written pages.
Those pages have since grown in number and share their head, header and footer
with the blog through `shared/`. No deployment step runs during local assembly.
See [release wiring](#release-wiring-schedule-and-rollback).

Keep the existing Synthetic Musings archive and feed at their current URLs.
Moving that archive would require its own redirect, licensing and canonical URL
plan. The new blog covers decisions a startup team faces when shipping AI.

## Decisions

| Choice | Why it matters |
|---|---|
| A nested Quarto website in `blog/` | A full conversion would put every consulting page and legacy redirect at risk. A second repository would need coordinated deployments. |
| One final directory at the domain root | The existing site uses root-relative assets. Serving a blog-only directory cannot exercise its links back to the rest of the site. |
| Quarto 1.10.20 with `theme: none` | The existing stylesheet owns the palette, type, header and footer. Blog rules are scoped to articles and listings. The version pin makes changes to generated markup reviewable. |
| One source for the site's navigation | Every page and article gets its head, header and footer from `shared/`. The narrow header is sized for six links and the booking button. |
| Links into the services added at build time | An article's source stays an article. `blog/calls-to-action.json` places one link between two named sections, and the consulting block at the end leads to the service's own page. The build fails if a section is renamed, for scheduled articles too. |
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
2. `scripts/build_site.py` copies the domain files, script, downloads, stylesheet
   and supported assets into a temporary directory. It stages the Quarto project
   there with only the selected article folders. The review build selects all
   articles and adds `--profile review`. The ordinary build selects only
   `draft: false` articles whose date is today or earlier in UTC. Pass
   `--today YYYY-MM-DD` to build another day's release. With zero selected
   articles it skips the blog entirely.
3. The script runs `quarto render . --no-execute` on the staged project. Quarto
   writes its own `_site/` inside that project. A full render refreshes the
   listing, feed and sitemap together. Quarto's intermediate files never enter Git.
4. Assembly copies rendered files under `blog/` in the final site. Only then
   does it insert the shared shell, social tags, structured data and links into
   the services. Quarto would otherwise interpret some leading slashes relative
   to the blog. Its scripts are deferred, and its popup files are dropped from
   pages without citations. The blog's stylesheet and each article's own script and
   styles carry a version in their address, because GitHub Pages lets a browser keep
   a file for ten minutes. A changed shell or unexpected Quarto template should
   prompt a review of `frame`, `lighten` and `integrate`.
5. `scripts/pages.py` assembles the hand-written pages. A part between
   `<!-- if:NAME -->` and `<!-- end -->` appears only when the build holds the
   blog or the article of that name, so a page can point to a scheduled article
   and the link appears on its day. The assembler advertises both sitemaps in the
   root crawler policy and normalizes blog sitemap URLs to the same
   trailing-slash form as canonical and RSS links.
6. `scripts/check_site.py` checks the file inventory, internal links, target IDs,
   titles, descriptions, canonical URLs, social images, structured data, contact
   and booking links, feed, sitemaps, dates and draft status before replacing the
   output directory.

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
closes it on exit. It tests every page at 320, 390, 768 and 1440 pixels, checks the
header, legacy campaign redirects, campaign tags, conversion events, newsletter
and booking paths, keyboard navigation, citation popups, the no-JavaScript
fallbacks, the article 4 table and the four test sets in the landscape article. It confirms that no
cookie or stored value is left behind. At desktop width it checks all 40 support
grading combinations and all 18 retrieval cases against their fixtures. It runs
axe on every page at the narrowest and widest sizes. Set
`QA_SCREENSHOTS=.quarto/qa` for local screenshots of the blog.
Manually inspect long equations, narrow screens, focus order and screen reader
output before release. Automated checks cover only part of accessibility.

External requests are blocked during the browser tests. They cancel each form
before it is sent, so they do not prove appointment availability, newsletter
delivery or analytics. Plausible needs the site added again and Formspree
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
read-only token. It then builds the scheduled articles too, so a link that would
break on a release day shows on the pull request. It never uploads or deploys.
[The wiring tests](../tests/test_site.py) hold these settings in place.

Two tests run on a pull request and not before a release: one for an old social
card or PDF, and one for an article without a link in the middle. Either is worth
fixing. Neither is worth holding up a scheduled article.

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

The release adds the article, its card, its place in the listing, the feed and
the sitemap, and any link to it marked `<!-- if:its-slug -->` on the hand-written
pages. With no live article, `_site/` holds the hand-written pages, no blog and
no link to one.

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
