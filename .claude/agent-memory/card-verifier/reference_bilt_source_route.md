---
name: bilt-source-route
description: Bilt's pricing, offer terms and Guides to Benefits are all public PDFs linked from the card page footer; the tiers carry different protections, and the Guide outranks the page FAQ
metadata:
  type: reference
---

Corrected 2026-11-07. An earlier version of this note said pricing and Guide
limits were not public and that all tiers shared five protections. All three
claims are wrong.

**Start from the PDFs in the footer of `bilt.com/card/{blue|obsidian|palladium}`.**
Ask the fetch tool for the page's links. WebFetch cannot parse these PDFs but
saves them, so read the saved copy with `pdftotext -layout` or the Read tool.

- Pricing, all three tiers: `legal.cardless.com/schumer/bilt/rates_and_fees.pdf`.
  It states the Prime Rate date and the margins, so APRs can be checked exactly.
- Agreements: `legal.cardless.com/cardholder_agreement/bilt_{blue,obsidian,palladium}/cardholder_agreement.pdf`.
- Offer terms: `bilt.com/terms/bilt-card-offer-terms`, with a "Last Updated" date.
- Bilt Cash: `bilt.com/terms/bilt-cash`. Earning: `bilt.com/terms/earn`.
- Guides: `bilt.com/terms/{blue,obsidian,palladium}-card-guide-to-benefits`.
- Partner news with exact dates: `newsroom.biltrewards.com`.

**The tiers carry different protections.** Blue has rental, purchase and cell
phone only. Obsidian adds trip cancellation, trip delay, extended warranty and
lost luggage. Palladium adds baggage delay and price drop. Check all three
Guides side by side.

**The Guide outranks the page FAQ.** Obsidian's FAQ says "primary MasterRental",
but all three Guides make it secondary unless you have no other insurance or
yours does not cover you abroad.

**Offer terms outrank the Palladium page on Bilt Cash timing.** The page FAQ says
January 1. The offer terms say account opening and each card anniversary.

**Partner data is the weak spot.** `support.biltrewards.com` returns 403, so its
partner list is only visible through search extracts. Bilt's own partner counts
conflict across pages (25, 27, 28), so 19 airlines and 7 hotels is a best reading.
Bilt publishes no fixed rate for statement credits or rent.

**Unknown bilt.com routes return HTTP 200 with an empty body.** A 200 is not
evidence a document exists. `help.bilt.com` and `card.bilt.com` are DNS failures.

**Column N.A. is the issuer and Cardless is the servicer.** Wells Fargo issued the
original card before the Feb 2026 relaunch.

**Updates from the 2026-12-31 run** (all three cards):

- **The Read tool renders every Bilt PDF** from WebFetch's saved copy, page by page.
  The offer terms, Bilt Cash terms and earning terms are PDFs now too.
- **The Offer Terms have separate sections for accounts opened before and on or after
  January 1, 2027.** "Card Anniversary Date" is a defined term: one year after the first
  day of the first billing cycle that begins after the account opens. A Legacy Election
  is only open to accounts on the Flexible Bilt Cash option.
- **The card pages lag the terms.** On 2026-12-31 the Obsidian and Palladium pages still
  sold the hotel credits and said nothing about 2027. The Offer Terms govern.
- **Partner ratios have a readable route**, which replaces the 403 support page:
  `bilt.com/learn/cards-that-transfer-to-united` carries a dated per-partner ratio table,
  and the `bilt.com/learn/transfer-bilt-points-to-{partner}` guides carry dated ratio
  changes (Hyatt's move to 4:3 came from there). The newsroom is the freshest source for
  new partners, and `bilt.com/rewards` lagged it by weeks.
- **The pricing PDF says only "Up to $41"** for late and returned payment fees. Read its
  title too: it was "No Intro" on 2026-12-31, when the 10% intro APR row was gone.
- **The Guide and the card page disagree on Priority Pass**: 1,700+ lounges against
  1,300+.
- **Second pass the same day:**
  - The trigger in the Offer Terms is the first Card Anniversary Date "on or after
    January 1, 2027", which can fall in 2028 for an account opened late in 2026. Do not
    shorten it to "in 2027". The Bilt Cash terms use that looser phrase themselves, but
    the Offer Terms definitions govern.
  - APRs reset quarterly (agreement V2.0 101626, section 7): the WSJ prime rate on the
    25th of January, April, July and October applies from billing cycles after the second
    business day of the next month. So Bilt's rates can lag a prime move by weeks.
  - Marriott's 20,000 to 25,000 transfer bonus is on `bilt.com/partner/marriott` and
    `bilt.marriott.com/en-us/terms`. The `learn/transfer-bilt-points-to-marriott` guess
    returns 404.
  - The card page links two Rates & Fees URLs (`/schumer/bilt/` and
    `/rates_and_fees/bilt/`). They are the same file.
  - Newsroom pages carry a metadata date that differs from the article dateline. Use the
    dateline. The Dec 30 ratio table omitted Lufthansa, added Dec 10.
  - Housing payments post to the card and are paid off from the linked bank account
    within 24 hours. Only the Blue card page says so.
