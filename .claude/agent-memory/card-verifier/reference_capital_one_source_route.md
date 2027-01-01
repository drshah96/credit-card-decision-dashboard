---
name: capital-one-source-route
description: Capital One's Schumer box sits behind a javascript:void(0) modal with no URL, so only the annual fee and purchase APR are fetchable
metadata:
  type: reference
---

**The "View important rates and disclosures" control is `href="javascript:void(0)"`.** It
opens a client-side modal with no crawlable URL, so the Schumer box cannot be
reached by fetch. This is the Citi problem in a milder form: the product page at
`capitalone.com/credit-cards/{slug}/` does render the **annual fee and the purchase
APR** server-side, and stops there.

So on a Capital One card, expect to confirm the annual fee, the purchase APR, the
presence or absence of an intro offer, the earn structure and the benefit list,
and to report every other fee `unverified`. The cash advance APR is the field most
worth flagging: issuers commonly price it above the purchase APR, so a stored
value identical to `variable_apr` is a plausible authoring error rather than a
confirmed match.

**The useful trick: when a card has a `secured_variant_id`, fetch both twins.**
The two product pages disclose different subsets of the same terms. On 2026-09-05
the secured Platinum page stated "No foreign transaction fees" and "No authorized
user fees" while the unsecured Platinum page stated neither. Read that as evidence
about the page you fetched, not about its sibling: it tells you where to look, and
it does not license carrying a value across.

**`capitalone.com/credit-cards/benefits/` is not an eligible-card list.** It names
cards only for lounge access. A card's absence from *that page* proves nothing.

**But `capitalone.com/credit-cards/benefits-guide/` is, and it is the richest
Capital One source there is.** It is a plain index of every Guide to Benefits by
network and card tier. Fetch the index for URLs rather than guessing, because
`ecm.capitalone.com` paths 403 when guessed. WebFetch cannot parse the PDFs but
saves the binary and prints the local path; read that path with the Read tool and
a `pages` range.

Most guide covers **name the exact products they cover** (partner guides may not) and carry an "in effect
as of" date and a form number, so it doubles as an eligibility list and stamps its
own freshness. **Absence from the guide is a positive finding.** That is how "no
trip delay, no cell phone, no emergency medical" were confirmed on
`capital-one-savor-one`, and how nine coverages the file had wrong or missing were
established on the same card.

**Fair-credit cards are bundled with the premium ones.** The Discover guide covers
"Venture, VentureOne, Savor, SavorOne, Quicksilver and QuicksilverOne" together, so
QuicksilverOne and the $39 SavorOne get the full benefit set. Any catalog entry
written on the assumption that a fair-credit Capital One card has thin coverage is
probably wrong. Re-check with
`grep -l '"network": "DISCOVER"' backend/data/cards/capital-one/*.json` against that guide.

**The product-page template is consistent across the line, so a fact present on a
sibling page and absent here is a real absence, not silence.** On 2026-09-05 the
Savor page stated a no-FX-fee line, a 5% Capital One Travel rate, a $200 bonus and
a 0% intro APR; the SavorOne page stated none of the four.

**Dead as of 2026-09-05**, eleven paths, do not re-spend fetches on them:
`/credit-cards/{disclosures,disclosure,terms,apply}/`, four spellings of the
agreement lookup, `/credit-cards/no-foreign-transaction-fee/`,
`/credit-cards/platinum-mastercard/`, and the help-centre fee pages. The CFPB
agreement database is form-driven and its issuer path guesses 404.

**Rate route, found 2026-11-07, corrected 2026-11-13:** `capitalone.com/credit-cards/lp/credit-card-agreements/`
lists quarterly agreement PDFs under `credit-card-agreements-q{N}-{YYYY}/`. The
generic consumer agreements give line-wide ranges with no product names. **Partner
and retail cards get their own named agreement with a full pricing table** (Key
Rewards, Kohl's, REI, BJ's, T-Mobile, Bass Pro, Cabela's and more), so use those
first. Swapping the quarter in the folder name reaches older versions, which is how
to date a change. The printed rate lags the Prime Rate by up to a quarter, so check
a live disclosure too: the retailer's application terms link 302s to
`disclosures.capitalone.com/disclosure.{id}.en-US.pdf`, and t-mobile.com and rei.com
print dated rates (both 403 directly, readable through r.jina.ai). Copies at
`card-apis.capitalone.com/disclosure.{id}.en-US.html` can be stale.

**Partner Guides to Benefits can be far thinner than the network-tier guide.** The
T-Mobile guide (`visa-signature-for-t-mobile.pdf`) has no insurance at all, while
the generic Visa Signature guide has purchase security and travel accident cover.
Never carry generic tier limits onto a co-brand. Partner guides sit under "Partner"
in the benefits-guide index, and some covers don't name the product (REI's says only
"Capital One World Elite Mastercard"), so rely on the index label. The modal's
footnote text is in the page HTML: ask WebFetch to quote footnotes by number.

**Application terms are a public PDF, found 2027-01-01. Use this first for rates and fees.**
`https://disclosures.capitalone.com/disclosure.{offerId}.en-US.pdf`, where `offerId` is the
`marketableOfferId` in the product page's "Apply now" link. It prints every APR tier, the
margins ("Prime plus ..."), the transfer fee, penalty fees, the welcome offer and the reward
terms. It carries no printed date; the files read on 2027-01-01 were created 2026-12-11 and
already priced at a 7.25% prime. Offer IDs that day: Venture X 43692, Venture 43814,
VentureOne 43820, Savor 43806, SavorOne 43595, Quicksilver 43797, QuicksilverOne 43587,
Quicksilver Secured 43602, Platinum 43579, Platinum Secured 43609. They can change, so take
the ID from the page.

Also learned that day:
- The product page's "Rate and fee information" link is a script-only popup with no URL.
  `capitalone.com/credit-cards/compare/` prints each card's purchase APR range.
- The terms put "activities" in the Capital One Travel rate (hotels, vacation rentals, rental
  cars and activities) on Venture, QuicksilverOne and Quicksilver Secured. Product pages leave
  it out.
- New PayPal Pay with Rewards enrollments are paused as of November 24, 2026
  (`learn-grow/money-management/redeem-rewards-with-paypal`).
- No Capital One page says which network a new Quicksilver, QuicksilverOne, Savor, SavorOne or
  Venture account is issued on. The Discover guide (in effect 02/01/2026) names those cards
  "on the Discover Network", and its warranty, price protection and baggage limits differ from
  the Mastercard guides. Until the network is known, those limits are unconfirmed.
- Lounge eligibility is listed on `capitalone.com/travel/lounges/`. A card it does not name
  has no lounge access.
- Writing a keyword like "gas stations" into a grocery row's category text made the ranking
  treat it as a gas rate. Put exclusions in `earn_note`, not in the category string.

**Co-brand re-read 2027-01-01.** Partner cards do not follow the own-brand route. Their apply links
carry a brand name, not an offer ID, and the disclosures that can be reached (REI 41840, Kohl's
41856) are stamped October 2026 at a 7.00% prime. The agreements say rates reset from the WSJ prime
on December 25 for billing cycles ending in February (Bass Pro and Cabela's: January billing
periods). So the stored rate is the one the issuer prints today, and the February figure is a
derived expectation until a Capital One document prints it. The Q3 2026 BJ's agreement prints
tiers that do not agree with each other. bjs.com, kohls.com and the Bass Pro and Williams-Sonoma
terms pages return 403.
