# Measuring what brings enquiries

The site counts visits and five actions. It sets no cookies, stores nothing in the browser
and never sends anything a visitor typed. `site.js` does all of it, and
`tests/browser.cjs` checks it. The [privacy page](../privacy/index.html) makes the same
promises to visitors, so change the two together.

## Switch it on

**Nothing is being counted yet.** The site is not registered in Plausible, which drops
events for a site it doesn't know. This was found on December 25, 2026. Only the account
owner can fix it.

1. In Plausible, add the site `genial-labs.com`. Nothing on the site needs to change.
   `site.js` already loads Plausible's general script under that name, so skip the new
   snippet that Plausible offers.
2. Under **Goals**, add five custom events. The names must match exactly.

   | Goal | Counts | Property |
   |---|---|---|
   | `Booking click` | The booking page was opened | `placement`, which button |
   | `Enquiry submit` | The contact form was sent | `service`, what they asked about |
   | `Checklist download` | The PDF or Markdown file was taken | `format` |
   | `Email click` | An email was started | `page` |
   | `Newsletter submit` | The sign-up form was sent | `page` |

   Goals work on every Plausible plan. The properties need its
   [Business plan](https://plausible.io/docs/custom-props/introduction). Without it, click a
   goal and read the list of pages to see where it happened.
3. Visit the site from a browser without an ad blocker, press a booking button and look for
   it in the dashboard. Plausible's own check may not find the script, because it starts
   after the page has loaded. Your visit in the dashboard is the proof.
4. Send one real message through the contact form and confirm that it arrives. Formspree
   asks the owner to confirm the first one.

## Links to use on LinkedIn

Send profile visitors and post readers to `/linkedin/`. It makes one offer, the evaluation
audit, and has the free checklist as a second step. It stays out of search because it
repeats the audit page.

| Where the link goes | Link |
|---|---|
| Website field or Featured section | `https://genial-labs.com/linkedin/?utm_source=linkedin&utm_medium=profile&utm_campaign=featured` |
| A post | `https://genial-labs.com/linkedin/?utm_source=linkedin&utm_medium=social&utm_campaign=2027-01-05-harness` |
| A direct message | `https://genial-labs.com/linkedin/?utm_source=linkedin&utm_medium=message&utm_campaign=intro` |
| A post about an article | `https://genial-labs.com/blog/posts/evaluate-ai-agents/?utm_source=linkedin&utm_medium=social&utm_campaign=evaluate-ai-agents` |
| A post about the checklist | `https://genial-labs.com/evaluation-checklist/?utm_source=linkedin&utm_medium=social&utm_campaign=checklist` |

Give each post its own `utm_campaign`, for example the date and a word. Use letters,
numbers, dots, hyphens and underscores, up to 60 characters. Anything else is dropped.

If a visit to `/linkedin/` arrives without tags, an enquiry that follows is still marked
`linkedin`, `social`, `linkedin-page`. Plausible only sees the address, so it lists the visit
under LinkedIn if the browser says where it came from, and as direct traffic if not. Filter by
the page `/linkedin/` to see them all.

## How a source reaches an enquiry

- The tags stay in the address as the visitor moves around the site. When they send the
  contact form, the email from Formspree holds `utm_source`, `utm_medium` and
  `utm_campaign`.
- The same email has `service` and `entry_point`. The second is the page that sent them,
  such as `evaluation` or `blog/evaluate-ai-agents`.
- A booking arrives through Google Calendar with none of this. Plausible shows which source
  and button led to a `Booking click`. For one person, ask on the call how they found you.

## What to look at each week

| Question | Where |
|---|---|
| Is anyone getting in touch? | `Booking click` and `Enquiry submit`, next to real bookings and emails |
| Which posts bring them? | Filter by goal, then look at campaigns |
| Which page does the work? | `placement` on booking clicks, or the list of pages on a smaller plan, and `entry_point` in the emails |
| Is the checklist earning its place? | `Checklist download`, and enquiries with the source `checklist` |

With a few visits a day these are counts to read one by one. A percentage of six visitors
means little, and an A/B test would need far more traffic than that.

## What it can't tell you

- Ad blockers hide some visits and events. So does leaving, or booking, before the page has
  finished loading. The counts are a floor.
- `Enquiry submit` and `Newsletter submit` count attempts. The emails are the proof.
- Plausible keeps no profile of a person, so it can't join a visit today to one last week.
