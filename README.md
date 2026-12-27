# genial-labs-site

Source for [genial-labs.com](https://genial-labs.com) — the consulting site for Ravi Kalia.

Plain static HTML. No build step and no framework. Seven pages, one stylesheet.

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
NOTES.md              working notes — not deployed
```

With no build step, the `<head>`, header and footer are repeated in every page. Change one,
change all seven. Links and assets start with `/`, so preview through a server, not by
opening a file.

The site was one page until December 2026. A short script in `index.html` sends old links
such as `/#contact` on to the page that now holds that section.

## Local preview

```sh
python3 -m http.server 8000
# then open http://localhost:8000
```

## Deployment

`.github/workflows/static.yml` runs on every push to `main`. It copies the site files
into `_site/` and publishes that directory to GitHub Pages — deliberately **not** the
repository root, so `README.md`, `NOTES.md` and `.gitignore` are never served. If you add
a new top-level file or page folder, add it to the `Assemble site` step, or it will not be
published. Add a new page to `sitemap.xml` as well, so that search engines find it.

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
