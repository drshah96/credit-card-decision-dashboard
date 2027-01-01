"""The published identity of the server. Changing the surface needs a new version entry."""

CONTRACT_VERSION = "1.3.1"

# Maps each published version to the SHA-256 of its canonical tools/list surface.
PUBLISHED_SURFACES: dict[str, str] = {
    "1.0.0": "398e7c443579925550100c028c6bfc6bb1aae4f889e1a2f508b53f007eec8ff0",
    # Adds review_overdue. Rankings skip rates most purchases don't earn, and review_due_on
    # stops at a card's first end or change date (ADR 0003 A27).
    "1.1.0": "0635081d4250116db0624f4c9419f6907e38f160a9bdf7ff67984a2041ab3aa5",
    # Adds the phone-internet category, narrows utilities and home-improvement, and keeps
    # store-only, closed-card and rotating rates out of whole-catalog rankings (ADR 0003 A28).
    "1.2.0": "305f63fe259894453862ac092ce935bd7c9dcd04d7e9730510ac90d32877626d",
    # No tool or field changes. review_due_on comes sooner: 30, 90 or 180 days by what the card
    # carries, where it was always 180, and dates written as "12/31/26" or "by <date>" now
    # count as end dates (ADR 0003 A29).
    "1.3.0": "9e6d046a8c200c8b6254b0b0b5a171ef8536377e5983d9e0e41f1d39ee7e99f2",
    # No tool or field changes. Once a card's interval runs out, review_due_on moves to the
    # first of the month, so checks made a day apart come due together. End dates stay exact.
    "1.3.1": "e6cd7e9176052b3f594ab2d07a73c3a11637a3247c81a2621c9a82d9eded8866",
}

SERVER_NAME = "thewalletaudit"
SERVER_TITLE = "The Wallet Audit"
SITE_URL = "https://thewalletaudit.com"
METHODOLOGY_URL = f"{SITE_URL}/methodology"
REPO_URL = "https://github.com/drshah96/credit-card-decision-dashboard"
MARKET = "US"
CURRENCY = "USD"
# How long a check of a card is relied on, by what the card carries (ADR 0003 A29). Issuers
# change fees and large credits most often, so those cards are re-read monthly.
REVIEW_DAYS_WITH_A_FEE_OR_LARGE_CREDIT = 30
REVIEW_DAYS_WITH_AN_INTRO_APR_OR_SMALL_CREDIT = 90
REVIEW_DAYS_OTHERWISE = 180
LARGE_CREDIT_DOLLARS = 100

DISCLAIMER = (
    "Informational data, not financial advice. Confirm current terms with the issuer before "
    "applying."
)

INSTRUCTIONS = (
    "Data on US consumer credit cards, hand-sourced from issuer terms by The Wallet Audit. "
    "Money is whole US dollars. A field with status not_recorded has no value in the catalog: "
    "that does not mean the card lacks the feature. An insurance level of unconfirmed means "
    "the same, and so does an empty insurance list. Every card carries provenance: the issuer "
    "page, the date the card was last checked against issuer documents, a review_due_on date "
    "after which that check should not be relied on, review_overdue once that date has passed, "
    "and not_checked, the areas that check "
    "could not confirm. partially_verified means not_checked is not empty, so values in those "
    "areas are unconfirmed. not_verified means no recorded check. Verdicts and credit tiers are "
    "editorial estimates. A credit default of 0 means no use is assumed, not that the credit "
    "is worthless, so call estimate_value with real usage before weighing credits. Rankings "
    "use the earn multiplier times the card's best realistic cents per point and never consider "
    "affiliate status. The welcome_bonus field is not served. A lounge_access of unconfirmed "
    "means the catalog cannot say whether the card has access. A card closed to new applicants, "
    "or one whose rewards are store_only, ranks only when card_ids are given, except store-only "
    "club cards in wholesale. Use find_cards to get card ids."
)
