---
name: us-bank-source-route
description: U.S. Bank's real terms document is hidden in page markup rather than visible copy, and it is unusually rich once found
metadata:
  type: reference
---

**The terms document is not linked in visible product-page copy.** Fetch the
product page and ask it to **list every hyperlink**. The link is in the markup,
labelled "Pricing and Terms", pointing at
`applications.usbank.com/oad/termsSimpleApply.controller`. A prompt asking the
product page for rates directly comes back empty, which makes the page look
silent when it is not.

The `offerId` in that URL is **per-card**, so it is never reusable. Re-derive it
from the product page rather than editing one by hand.

**That document is the richest U.S. Bank source there is** and renders to a plain
fetch with no JavaScript: the full APR table, minimum interest charge, the
ExtendPay fee, and the complete rewards terms including tier thresholds, caps,
category exclusions, redemption rates, expiry, and joint-account and
authorized-user rules. One fetch cannot pull it all. Ask narrow questions across
several fetches against the same URL, or the summariser drops whole sections and
reports them absent.

Its date is an "accurate as of MM/YYYY" string rather than a version id.

**Absence was unprovable for U.S. Bank until 2026-11-13** (see the
`mycardgtb.com` correction below, which now makes it provable). Before that there
was no reachable Guide to Benefits and no eligible-card list, so an `insurance[]`
entry at `level: "none"` stayed unverified rather than confirmed. This is the opposite of Capital One, whose
per-network PDFs do prove absence, and of Amex and Chase, whose per-benefit pages
do. Dead as of 2026-09-05: `credit-card-agreements.html`,
`credit-card-benefits.html`, `visa-signature-benefits.html` and
`{slug}-pricing.html` all 404, and the agreement catalog at
`applications.usbank.com/oad/catalog/cmas.controller` loads but names no
individual card.

**To check whether a card is still open**, `usbank.com/credit-cards.html` lists
every open card with a live Apply now link into `onboarding.usbank.com`.

**Route corrections found 2026-09-05, after the note above was written.** Some
product pages (Split, for one) link `applications.usbank.com/pdap/terms` instead,
which is a JavaScript shell and yields nothing. The `termsSimpleApply.controller`
endpoint still works and accepts those cards' offerIds, so the route survives even
where the on-page link does not: take the offerId from the broken link and rebuild
the working URL.

A Guide to Benefits route **does** now exist at `mycardgtb.com/{slug}`, linked from
some product pages as "Guide to Benefits (PDF)". A plain fetch still returns only a
table-of-contents stub, but **read through r.jina.ai it returns the full dated
Guide with section headings** (checked 2026-11-13 on Altitude Connect, effective
3/1/26), so absence is provable after all. The Program Rules page,
`rewards.usbank.com/benefits/card/{CardName}Benefits/program-rules`, linked from a
product page footnote, carries the charity match, transfer caps and streaming
merchant list. On Altitude Connect the terms document had nothing on authorized
users, so don't count on it for that.

**A portfolio-wide authoring error worth knowing:** all the U.S. Bank files stored
`cash_advance_apr` as a range, `29.49%-30.49%`. U.S. Bank prints a **single**
Prime-based rate, 30.49%. Corrected on Smartly, Altitude Go, Cash+ and Shield in
Sep 2026; the two secured twins still carry the range and need their own read.

**Re-read 2027-01-01.** `applications.usbank.com/oad/termsSimpleApply.controller?offerId=..&locationCode=..&sourceCode=..`
loaded for every open card and said "accurate as of 01/2027". Take the three values from the
card's apply or terms link. Product pages print rates as "$" placeholders. A card whose own
offerId returns "ERROR: OAD-900-999" while other cards' terms load has had its offer withdrawn,
which is how Split still reads.

- `rewards.usbank.com/benefits/card/{Card}Benefits` lists each card's benefits but needs a
  script-rendering fetch; a plain fetch shows "No Benefits Found". Slugs are not guessable
  (the Secured Visa is `SecBenefits`, Altitude Go Secured is `AltitudeGoSecBenefits`).
- `mycardgtb.com` Guides returned 404 for most cards that day. Shield's loaded at
  `mycardgtb.com/shield/` and showed rental coverage is primary outside your country of residence.
- Help articles KB0238124 and KB0238524 cover all secured cards: no authorized users, a review
  after 12 months, and the deposit returned within one to two billing cycles.
- Cash+ rewards expire 36 months after the billing cycle they were earned in. Altitude Go
  points expire after 12 statement cycles with no activity.
- Smartly's undated program rules still show a $5,000 first tier and a Travel Center rate that
  the 01/2027 terms do not. Follow the terms.
