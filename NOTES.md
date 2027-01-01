# Working notes

Internal. Excluded from the deploy by the `Assemble site` step in
`.github/workflows/static.yml` — check that still holds before adding anything candid here.

---

## Blocked on content from Ravi

These are the slots the site is currently missing. Everything else has shipped.

### 1. Detail for the SoFi card

An outcome with a number and the stack would strengthen it.

### 2. Testimonials

One quote is on the home page, word for word from LinkedIn. For more, copy the
`.testimonial` figure. Needed per quote: the exact words, name, role, and permission.

### 3. Availability and location

The About section says "a small number of engagements at a time" and nothing else. A
buyer self-qualifies on where you are, which timezones you work across, and whether you
have capacity this quarter. Needed: base city, working timezones, and a current capacity
line ("two slots from November") that you are willing to keep up to date.

### 4. Ritual.co job title

The card and the work-history entry both say "machine learning and data engineering".
That is a description of the work taken from a colleague's LinkedIn recommendation, not a
title — the profile has no experience entry for Ritual. Send the real title.

### 5. Do the offer names match how you sell?

`services/index.html` names six engagements, with a card for each on the home page: evaluation & calibration audit, agent & retrieval
build, causal measurement, applied ML for scientific data, fractional ML lead, team
workshops. Causal measurement and workshops were added in December 2026 and confirmed
by Ravi. Since January 2027 each home-page card leads with the buyer's question, with the
engagement's name and length beneath it. Durations are
stated, prices are not. If you pitch these differently on calls, the page should match
the pitch rather than the other way round.

### 6. Years of experience

Left out of the hero because there is no verified start year. Give one and it goes in.

### 7. Sargassum detector outcome

Now in the compact "Also" list rather than a full card, because it claims no result. If
there is detection performance, or it was used operationally, it earns a card back.

### 8. Results the offer cards cannot state yet

Since January 2027 every offer says what the buyer gets and every case study leads with
what came of it. Where the site has no result on record, the card says less than it
could. Each of these would let one say more.

- **Kriya.** Did the models change what the lab tested? Candidates screened against
  candidates assayed, how the model's picks did, and which parts were Ravi's.
- **Fractional ML lead.** One team led part-time, how long for and what shipped. Until
  then the card rests on the Ritual.co meet-ups.
- **Causal measurement.** The only proof is a teaching deck. One measurement, even
  anonymised, with the question, the method, the effect and its interval.
- **Evaluation audit.** Has an audit changed a decision to ship? Does the suite stay in
  the client's repository?
- **Length and price.** Two offers say "Project length varies" and none has a price. A
  typical range, or a fixed fee for the audit.
- **Workshops.** How many teams or people taught, and any teaching credential that is
  not yet on the site.

---

## Why the site is several pages (December 2026)

- **What the site is for.** In Hinge's 2014 survey of 1,028 buyers of professional services,
  80.8% check a provider by looking at the website. In its 2018 study 59.5% look for a provider
  by asking their network, 18.2% by searching online. So most visitors have probably
  already heard the name and are checking it.
- **What that means for the pages.** The home page has to answer who, what, proof and how
  to get in touch without a click to another page. The other pages hold the detail, and each has an
  address that a referrer can send or a search can find.
- **How strong the evidence is.** We found no controlled test of one page against several
  for a consultancy. Tests of real photos mostly favour them, but the tests are small, old
  and run by vendors of testing software. Treat both changes as sensible, not proven.
- Sources: [Beyond Referrals, 2014](https://kevin.lexblog.com/wp-content/uploads/sites/111/2014/02/HIN-BeyondReferrals-Report-021314-1.pdf),
  [Inside the Buyer's Brain, 2018](https://hingemarketing.com/wp-content/uploads/2018/09/Research-2018-IBB-SecondEdition-ExSumm.pdf).

---

## Verified, do not re-litigate

- **Open-source scope.** The site claims three merged commits to PyTorch Geometric and
  one to einops, because that is what is verifiable. The GitHub profile also shows forks
  of `mlx`, `mlx-graphs` and `pytorch-frame` with no upstream commits; those are
  deliberately not claimed. A technical buyer checks this in under a minute. If there are
  contributions under another account or email, send them and the claim widens.
- **The Nov 2025 `content-update` copy is gone on purpose.** It described Genial Labs as
  having "a talented team of AI engineers and researchers" and listed twelve buzzwords
  under Expertise. Both work against the current positioning. Do not restore them from an
  older commit.

---

## Open items

- **Blog launch schedule (approved 2027-01-01).** Article 1 went live that day. Articles 2,
  3 and 4 follow on 2027-01-05, 01-08 and 01-12, and the tabular landscape on 01-15.
  The daily Pages run publishes them at 14:17 UTC. If one has not appeared by 15:00 UTC,
  look at the run in the Actions tab. This item can go after January 15.
- **Formspree delivery is still unproven.** Formspree requires the owner to confirm the
  first submission on a new form before it starts delivering. Submit the live form once,
  confirm the email, and this line can go. The `mailto:` fallback works regardless.
  Every article now ends by sending readers to that form.
- **Analytics are not recording (found 2026-12-25).** The per-site script in `index.html`,
  `https://plausible.io/js/pa-r79QP5jHw7O4InoilgaQ0.js`, returns 404 (still so on
  2027-01-01), so nothing is being counted, the blog launch included. Check in Plausible
  whether the trial or subscription lapsed or the site was
  removed. If it issues a new script URL, replace the one in all seven pages and the README.
  The blog build copies the snippet from `index.html`, so the blog follows.
  Then switch on outbound-link tracking in the site settings and mark the booking link as a
  goal.
- **The clustering card depends on a check that is still open.** The research site says some
  classification models will be refitted, and that a verdict could change. When that is done,
  recheck "17 of the 22, tied on 2 and lost on 3" and the kernel-method sentence in
  `work/index.html`, and the short version on the home page.
- **Course readiness.** The growth marketing, NLP and RL course sites say they are not yet
  ready to teach. Ravi confirmed they stay listed. The page says some labs are still being tested; remove that line when all
  three are cleared.
- **The blog is on the wrong domain.** 250+ posts at `project-delphi.github.io` give all
  their topical authority to a domain that is not yours. Moving them to
  `genial-labs.com/writing` is the biggest inbound-search lever available, but it needs a
  static site generator and therefore a build step. The site has had both since the
  Quarto blog at `/blog/` launched on 2027-01-01. Moving the archive still needs its own
  redirect, licensing and canonical URL plan.
- **Favicon** is re-exported square at 96×96 from `assets/brain_logo.png`:
  `sips -z 96 96 ./assets/brain_logo.png --out ./assets/favicon.png` (lowercase `-z`
  takes height then width).
