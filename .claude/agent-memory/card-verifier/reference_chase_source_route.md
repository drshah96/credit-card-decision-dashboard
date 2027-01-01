---
name: chase-source-route
description: How to reach Chase rates and per-card benefit lists, and the generic-agreement trap that produces a wrong APR for a named card
metadata:
  type: reference
---

**The pricing-and-terms table is the authoritative rates source** and fetches as
clean HTML. It is one link off the product page, at
`sites.chase.com/services/creatives/pricingandterms.html/content/dam/pricingandterms/LGC{NNNNN}.html`.
It carries its own "Disclosure Date" and a "Prime Rate as of" line, so it stamps
its own freshness. The `LGC` code is per-offer, so record this route rather than
a URL and re-find the code from the product page.

**Do not read APRs off the Chase product page.** It interleaves the penalty rate
into the purchase APR string and renders garbage such as
"18.24% and 29.99%-27.74% and 29.99%". The pricing table is the fix.

**The generic agreement trap.** `chase.com/content/feed/public/creditcards/cma/Chase/COL00095.pdf`
fetches cleanly and looks authoritative, but it is a **generic** agreement that
names no card. On `chase-slate-edge` its cash advance APR (28.49%) contradicted
the card's own pricing table (28.99%), and citing it would have put a wrong rate
in the catalog. Always prefer the card-specific `LGC` table, and never cite a
Chase PDF that does not name the card.

**Dead ends, do not spend calls on them:** the cardmember agreement selector at
`chase.com/personal/credit-cards/cardmember-agreement` defers to sign-in and
`.../card-agreements` 404s; `chasecardbenefits.com` is an empty JS shell;
`chase.com/card-benefits/{card}/more` 301s into `secure.chase.com` login; the
rewards program agreement PDF does not parse.

**Per-card benefit lists live in the education articles**, shape
`chase.com/personal/credit-cards/education/chase-cards/chase-{family}-benefits-guide`.
These enumerate coverage per card in a family, so **absence from a row is a
positive finding**. That is how "cell phone protection: not covered" was
confirmed for `chase-freedom-unlimited` against `chase-freedom-flex`, which has it.

**Transfer partners are login-gated.** Chase publishes its Ultimate Rewards
partner list only inside the signed-in portal; the public education pages name a
subset and are not a complete list. Report those ratios unverifiable from public
sources rather than working the problem. Chase does publicly state that transfers
require a Sapphire Preferred, Sapphire Reserve or Ink Business Preferred, so a
Freedom card's empty transfer block is confirmable.

**Two catalog conventions worth knowing before reporting a Chase discrepancy:**

- `returned_check_fee: null` is correct for Chase, whose terms state "None". All
  19 Chase files store null. This is the opposite of Amex, where null is a gap
  against a published $38. Re-check with the card's own pricing table.
- `balance_transfer_fee` is stored as the go-to tier only ("$5 or 5%") in all 19
  Chase files, which **omits the intro tier** ("$5 or 3% within 60 days of account
  opening") on every card that has an intro balance transfer offer. Confirmed on
  `chase-freedom-unlimited`; suspected on `chase-freedom-flex` and any other Chase
  card with an intro BT period. Re-check with:
  `grep -l '5% of the amount of each transfer' backend/data/cards/chase/*.json`

**Updates from the 2026-12-31 run** (`chase-freedom-flex` and both IHG cards):

- **The Rewards Program Agreement does parse**, correcting the dead-end line above.
  The product page's "Rewards Program Agreement" link 301s to
  `asset.chase.com/content/dam/card/rulesregulations/en/RPA{NNNN}_Web.pdf`. WebFetch
  returns garbage for it but saves the binary, and the Read tool's `pages` argument
  renders it. It carries dated earn-rate blocks, which is where a phased rate change
  is spelled out.
- **The product page APR can lag its own LGC table.** On 2026-12-31 the Freedom Flex
  page still showed 18.49%-27.99% while its linked table, dated 12/15/2026 at a 7.25%
  prime, showed 18.74%-28.24%. One more reason to take rates only from the table.
- **Freedom's 5% calendar is on the product page, but the activation deadline is not.**
  The deadline is on `chase.com/personal/credit-cards/freedom/flex-learnmore`. The old
  `freedomfive` URL 301s to the product page. Past quarters drop off the page, so last
  year's calendar cannot be re-verified.
- **Rental dollar limits for the Freedom family** are in
  `.../education/chase-cards/what-to-know-about-chase-freedom-car-rental-insurance`,
  not in the family benefits guide.
- **Co-brand cards have `chase.com/personal/credit-cards/{family}/{card}/{card}-protection`
  and `-perks` pages** with headline insurance limits. They give no rental cap.
- **A network-tier Guide to Benefits can be cited when the card's own product page
  links it.** The no-fee IHG card links BGC11364 (World and World Elite Mastercard),
  which never names the card. A BGC PDF found by search is different: two turned out
  to belong to other cards, so identify one from its first pages before using it.
- **`balance_transfer_fee` on `chase-freedom-flex` does carry the intro tier**, so the
  suspicion above no longer applies to that file.
- **ihg.com returns 403 to WebFetch.** IHG has no single ratio table, but each partner
  has its own page at `ihg.com/onerewards/content/us/en/earn-rewards/miles/{partner}`
  with a "Convert existing points" ratio, and the tier benefits table is at
  `/onerewards/content/us/en/tier-benefits`. A partner that has ended redirects to
  `/deals/promotion-ended`. The list at `/earn-rewards/miles` is of partners you earn
  with on stays, so it does not settle which ones take conversions.
- **Second pass the same day:**
  - IHG Premier's agreement is RPA0529 and the no-fee card's is RPA0306, both dated
    07/03/2026. Each has a "Starting January 1, 2027" earn block, and the cut-over runs
    by posting date.
  - IHG Premier has no public Guide to Benefits, so its rental cap, purchase protection
    account cap and 24-hour travel accident cover cannot be confirmed.
  - The Freedom Flex Guide to Benefits is BGC11542 (effective 09/20/26), linked from the
    product page.
  - Chase's transfer education page names three cards that unlock transfers. The
    Sapphire Reserve for Business agreement (RPA0544_0545) shows a fourth.
  - Elite Night Credits are on both IHG product pages: 15 a year plus spend-based ones
    on Premier, 5 a year on the no-fee card.

**Re-read 2027-01-01 (Sapphire and Freedom cards, Slate Edge).**
- Every pricing table linked from a product page was dated 12/15/2026 at a 7.25% prime, and
  every product page still printed the older rate. Take rates from the table.
- Sapphire benefit terms with their end dates are on
  `chase.com/personal/credit-cards/offerdetails/chasesapphire` (about 123k characters, read it
  in chunks). It showed the Reserve's "$250 Credit for Select Hotels" as 2026 only, and the
  Preferred's Apple TV offer with a December 31, 2026 activation deadline.
- Slate Edge's product URL now opens the general card page and the card is missing from
  `creditcards.chase.com/all-credit-cards`, which lists "Slate" instead. Its cardmember page
  (`chase.com/personal/credit-cards/slate/slate-edge`) is still up.
- The DashPass perk on Freedom cards is a $10 checkout discount each quarter while enrolled,
  not a statement credit.
- Dates written as "12/31/26" in card copy are not read by the due-date parser, which is how
  the Reserve's ended credit went unflagged. Write "Dec 31, 2026".

**Co-brand re-read 2027-01-01.** Every co-brand product page links a pricing table
(`LGCxxxxx.html`, dated 12/15/2026 at a 7.25% prime) while the page itself still printed the older
rate, so take rates from the table. Partner-program pages that settled things:
- Southwest's 2027 changes: `southwest.com/rapid-rewards/2027/faq/`, `/2027/help/` and
  `/2027/companion-pass-changes/`. Chase's own Southwest pages still carried the old tier-point
  copy next to the new terms.
- United: `chase.com/personal/credit-cards/offerdetails/emob/united` holds the credit terms for all
  three cards (booking channel, yearly rideshare opt-in, anniversary versus calendar years).
- Marriott's airline chart lists 37 partners although the page text says 38.
- Hyatt's pages refuse automated reads, so Hyatt transfer ratios and status benefits stay unchecked.
The Visa Signature guide `BGC11359_v2` covers the Southwest Premier and Priority, Amazon and Disney
cards. The Southwest Plus page links no guide.
