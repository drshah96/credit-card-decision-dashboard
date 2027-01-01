"""Keeps backend/data/refresh honest. A date in these files is published to third parties."""

import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.models import Card
from backend.refresh.state import (
    REFRESH_DIR,
    VerificationState,
    degraded,
    facts_digest,
    load_all,
)

CARDS_DIR = Path(__file__).parent.parent.parent / "backend" / "data" / "cards"

# A frozen record of past events, so copying a backfilled date onto another card fails.
BACKFILL: dict[str, tuple[str, frozenset[str]]] = {
    "1de0ac5abec4103d96dcc381078ca3ee1d2c3efe": (
        "2026-09-05",
        frozenset(
            {
                "chase-freedom-flex",
                "chase-freedom-rise",
                "chase-freedom-unlimited",
                "chase-ihg-one-rewards-premier",
                "chase-ihg-one-rewards-traveler",
                "chase-marriott-bonvoy-bold",
                "chase-marriott-bonvoy-boundless",
                "chase-sapphire-preferred",
                "chase-sapphire-reserve",
                "chase-slate-edge",
                "chase-southwest-rapid-rewards-plus",
                "chase-southwest-rapid-rewards-premier",
                "chase-southwest-rapid-rewards-priority",
                "chase-united-club-infinite",
                "chase-united-explorer",
                "chase-united-quest",
                "chase-world-of-hyatt",
            }
        ),
    ),
    "54f0d72c12208c45f24898d3617a26a0296cb024": (
        "2026-09-05",
        frozenset(
            {
                "citi-aadvantage-executive",
                "citi-aadvantage-globe",
                "citi-aadvantage-mileup",
                "citi-aadvantage-platinum-select",
                "citi-diamond-preferred",
                "citi-double-cash",
                "citi-secured",
                "citi-simplicity",
                "citi-strata-elite",
                "citi-strata-premier",
                "citi-strata",
            }
        ),
    ),
    "89bc4442b6227d64c9b9c346e0b988ec2598116c": (
        "2026-09-05",
        frozenset(
            {
                "bofa-bankamericard-secured",
                "bofa-bankamericard",
                "bofa-cash-rewards-secured",
                "bofa-customized-cash-rewards",
                "bofa-premium-rewards-elite",
                "bofa-premium-rewards",
                "bofa-travel-rewards-secured",
                "bofa-travel-rewards",
                "bofa-unlimited-cash-rewards-secured",
                "bofa-unlimited-cash-rewards",
            }
        ),
    ),
    "99058a0186dd0d6c093f2a5f8d48fa51769420c8": (
        "2026-09-05",
        frozenset(
            {
                "amex-blue-cash-everyday",
                "amex-blue-cash-preferred",
                "amex-delta-skymiles-blue",
                "amex-delta-skymiles-gold",
                "amex-delta-skymiles-platinum",
                "amex-delta-skymiles-reserve",
                "amex-gold",
                "amex-green",
                "amex-hilton-honors-aspire",
                "amex-hilton-honors-surpass",
                "amex-hilton-honors",
                "amex-marriott-bonvoy-bevy",
                "amex-marriott-bonvoy-brilliant",
                "amex-platinum",
            }
        ),
    ),
    "cf1ab028b88caa89ff1bf32ca2b0564d170d2ee8": (
        "2026-09-05",
        frozenset(
            {
                "capital-one-platinum-secured",
                "capital-one-platinum",
                "capital-one-quicksilver-one",
                "capital-one-quicksilver-secured",
                "capital-one-quicksilver",
                "capital-one-savor-one",
                "capital-one-savor",
                "capital-one-venture-one",
                "capital-one-venture-x",
                "capital-one-venture",
            }
        ),
    ),
    "367edbe845e12795543058e04cf394f269bc1f23": (
        "2026-09-06",
        frozenset(
            {
                "us-bank-altitude-go",
                "us-bank-cash-plus",
                "us-bank-shield",
                "us-bank-smartly",
                "us-bank-split",
                "wells-fargo-active-cash",
                "wells-fargo-reflect",
            }
        ),
    ),
    "405c511480a05952bfbb77ab6b9ca4d8da2765c7": (
        "2026-09-06",
        frozenset(
            {
                "bilt-blue",
                "bilt-obsidian",
                "bilt-palladium",
                "discover-it-cash-back",
                "discover-it-chrome",
                "discover-it-miles",
                "discover-it-secured",
                "discover-it-student-cash-back",
                "discover-it-student-chrome",
                "us-bank-altitude-connect",
                "us-bank-altitude-go-secured",
                "us-bank-cash-plus-secured",
                "us-bank-secured",
                "wells-fargo-autograph-journey",
                "wells-fargo-autograph",
                "wells-fargo-choice-privileges-select",
                "wells-fargo-choice-privileges",
            }
        ),
    ),
}

# The November 2026 refresh (PR #268). Each card cites the commit that last changed its facts.
NOVEMBER_2026: dict[str, tuple[str, frozenset[str]]] = {
    "98940f63d267723d4fb6cc1367be132a71708728": (
        "2026-11-07",
        frozenset(
            {
                "amex-blue-cash-everyday",
                "amex-blue-cash-preferred",
                "amex-delta-skymiles-blue",
                "amex-delta-skymiles-gold",
                "amex-delta-skymiles-platinum",
                "amex-gold",
                "amex-green",
                "amex-hilton-honors",
                "amex-hilton-honors-aspire",
                "amex-hilton-honors-surpass",
                "amex-marriott-bonvoy-bevy",
                "amex-marriott-bonvoy-brilliant",
            }
        ),
    ),
    "3bc2fe4a44851e0bf3e7e0ccebb4959b9e72c3d8": (
        "2026-11-07",
        frozenset(
            {
                "chase-amazon-prime-visa",
                "chase-disney-premier",
                "chase-freedom-flex",
                "chase-freedom-rise",
                "chase-freedom-unlimited",
                "chase-ihg-one-rewards-premier",
                "chase-ihg-one-rewards-traveler",
                "chase-marriott-bonvoy-bold",
                "chase-marriott-bonvoy-boundless",
                "chase-sapphire-preferred",
                "chase-sapphire-reserve",
                "chase-southwest-rapid-rewards-plus",
                "chase-southwest-rapid-rewards-premier",
                "chase-southwest-rapid-rewards-priority",
                "chase-world-of-hyatt",
            }
        ),
    ),
    "da76a45dae3fa3107d841f05ea4d6ff7bbc6a2de": (
        "2026-11-07",
        frozenset(
            {
                "bofa-bankamericard",
                "bofa-bankamericard-secured",
                "bofa-premium-rewards",
                "bofa-premium-rewards-elite",
                "bofa-travel-rewards",
                "bofa-travel-rewards-secured",
                "bofa-unlimited-cash-rewards",
                "bofa-unlimited-cash-rewards-secured",
            }
        ),
    ),
    "93b8c86d046b1478ff85c14da6d4582c3938a1c9": (
        "2026-11-07",
        frozenset(
            {
                "capital-one-platinum",
                "capital-one-platinum-secured",
                "capital-one-quicksilver",
                "capital-one-quicksilver-one",
                "capital-one-quicksilver-secured",
                "capital-one-savor",
                "capital-one-savor-one",
                "capital-one-venture-one",
            }
        ),
    ),
    "c4677373bcb5d7f6a590ad9c231601e72b0818ab": (
        "2026-11-07",
        frozenset(
            {
                "citi-aadvantage-executive",
                "citi-aadvantage-globe",
                "citi-aadvantage-mileup",
                "citi-aadvantage-platinum-select",
                "citi-diamond-preferred",
                "citi-double-cash",
                "citi-secured",
                "citi-strata",
                "citi-strata-elite",
                "citi-strata-premier",
            }
        ),
    ),
    "40b86fa9c112c55a16d35179ed97a51b70478704": (
        "2026-11-07",
        frozenset(
            {
                "us-bank-altitude-connect",
                "us-bank-altitude-go",
                "us-bank-altitude-go-secured",
                "us-bank-secured",
                "us-bank-shield",
            }
        ),
    ),
    "263734a0048b069d2531d32cc89a75539deb3d4a": (
        "2026-11-07",
        frozenset(
            {
                "wells-fargo-active-cash",
                "wells-fargo-autograph",
                "wells-fargo-autograph-journey",
                "wells-fargo-choice-privileges",
                "wells-fargo-choice-privileges-select",
                "wells-fargo-one-key",
                "wells-fargo-one-key-plus",
                "wells-fargo-reflect",
            }
        ),
    ),
    "6329b2d100ef598daab31fcd435b15e4d1cca22d": (
        "2026-11-07",
        frozenset(
            {
                "discover-it-cash-back",
                "discover-it-chrome",
                "discover-it-miles",
                "discover-it-secured",
                "discover-it-student-cash-back",
                "discover-it-student-chrome",
            }
        ),
    ),
    "485c9af69a5d2d6dc41fc2d8c41dcaee7944ecd5": (
        "2026-11-07",
        frozenset({"chase-united-club-infinite", "chase-united-explorer", "chase-united-quest"}),
    ),
    "5423930161a1db97ef50e7522c46ebb8422d9e89": (
        "2026-11-07",
        frozenset(
            {
                "amex-delta-skymiles-reserve",
                "amex-platinum",
                "bilt-blue",
                "bilt-obsidian",
                "bilt-palladium",
                "bofa-cash-rewards-secured",
                "bofa-customized-cash-rewards",
                "capital-one-venture",
                "capital-one-venture-x",
                "chase-slate-edge",
                "citi-simplicity",
                "us-bank-cash-plus",
                "us-bank-cash-plus-secured",
                "us-bank-smartly",
            }
        ),
    ),
}

# Checks a person made by hand, recorded against the commit whose facts they confirm.
OWNER_CHECKS: dict[str, tuple[str, frozenset[str]]] = {
    # Amex Green closed to new applicants: missing from Amex's personal card list, and its page
    # redirects to that list, seen in a browser on 2026-11-08.
    "8025eabaa8e639abc9c20e96ee7d0c37f5ad2f8a": ("2026-11-08", frozenset({"amex-green"})),
}

# The 19 retail co-brands the November pass skipped, plus a re-check of Altitude Connect before
# its GigSky perk's end date. Read against filed pricing tables, Guides and retailer terms.
RETAIL_2026_11: dict[str, tuple[str, frozenset[str]]] = {
    "b9a5128809470dc88f378bf0bb945b62d6c54e2e": (
        "2026-11-13",
        frozenset(
            {
                "capital-one-bass-pro-cabelas-club",
                "capital-one-bjs-one",
                "capital-one-bjs-one-plus",
                "capital-one-key-rewards",
                "capital-one-kohls-rewards",
                "capital-one-rei-co-op",
                "capital-one-tmobile",
                "citi-att-points-plus",
                "citi-best-buy-visa",
                "citi-bloomingdales",
                "citi-costco-anywhere-visa",
                "citi-dillards",
                "citi-exxonmobil-smart-card-plus",
                "citi-goodyear",
                "citi-home-depot-consumer",
                "citi-llbean",
                "citi-macys",
                "citi-tractor-supply",
                "citi-wayfair",
                "us-bank-altitude-connect",
            }
        ),
    ),
    # Re-recorded after the code review on the same day changed these cards' facts.
    "eb9a4bfacb001cf93b7ae7c962c05f417b3f63c3": (
        "2026-11-13",
        frozenset(
            {
                "capital-one-rei-co-op",
                "citi-att-points-plus",
                "citi-best-buy-visa",
                "citi-costco-anywhere-visa",
                "citi-dillards",
                "citi-exxonmobil-smart-card-plus",
                "citi-home-depot-consumer",
                "citi-tractor-supply",
            }
        ),
    ),
}

# Double Cash and Simplicity rates re-read from Citi's own pricing for new applicants, which the
# November pass could not reach. The rest of each card was last checked on 2026-11-07.
CITI_APR_2026_11: dict[str, tuple[str, frozenset[str]]] = {
    "f178a339058589e7fb9f3d36e7f51a38ec4fe9e9": (
        "2026-11-13",
        frozenset({"citi-double-cash", "citi-simplicity"}),
    ),
}

# The two U.S. Bank cards that went overdue: Altitude Connect after its GigSky perk ended on
# Dec 1, and Split, whose record had been null since November. Split's "not offered on
# usbank.com" status is an owner check; its rates and fees could not be re-read.
US_BANK_2026_12: dict[str, tuple[str, frozenset[str]]] = {
    "bad30b3ddb9eb355b62b450b7f839081efbf0901": (
        "2026-12-06",
        frozenset({"us-bank-altitude-connect", "us-bank-split"}),
    ),
}

# The seven cards whose served text carried a term that ended on Dec 31, 2026 or changed on
# Jan 1, 2027: Platinum's one-night hotel stays, Freedom Flex's Q4 categories, the phased earn
# rates on the two IHG cards, and Bilt's 2027 credits. Each card was re-read in full, not just
# the dated term, which is how the prime rate rise and Bilt's missing intro APR turned up.
YEAR_END_2026: dict[str, tuple[str, frozenset[str]]] = {
    "c682d51644e6bcf3837a1273e4cd36bf0f6c4779": (
        "2026-12-31",
        frozenset(
            {
                "amex-platinum",
                "bilt-blue",
                "bilt-obsidian",
                "bilt-palladium",
                "chase-freedom-flex",
                "chase-ihg-one-rewards-premier",
                "chase-ihg-one-rewards-traveler",
            }
        ),
    ),
}

# Double Cash and Simplicity again, this time read in full. The prime rate rose to 7.25% on Dec 10,
# so both APR ranges sit 0.25 points above the November read.
CITI_2026_12: dict[str, tuple[str, frozenset[str]]] = {
    "9796227a2eaab5d76294e283b7f849dc505b8675": (
        "2026-12-31",
        frozenset({"citi-double-cash", "citi-simplicity"}),
    ),
}

# The 52 issuer-brand cards (the site's "Proprietary Cards") that the Dec 31 pass did not cover, bar
# Amex Green, which keeps its owner check. The owner found Sapphire Reserve still listing a hotel
# credit that ran only through 2026, so each was re-read in full. Nearly every APR had moved 0.25
# points with the prime rate.
PROPRIETARY_2027_01: dict[str, tuple[str, frozenset[str]]] = {
    "73a03c408fc4a54237ff0b97c8dce5675dd45ad6": (
        "2027-01-01",
        frozenset(
            {
                "amex-blue-cash-everyday",
                "amex-blue-cash-preferred",
                "amex-gold",
                "bofa-bankamericard",
                "bofa-bankamericard-secured",
                "bofa-cash-rewards-secured",
                "bofa-customized-cash-rewards",
                "bofa-premium-rewards",
                "bofa-premium-rewards-elite",
                "bofa-travel-rewards",
                "bofa-travel-rewards-secured",
                "bofa-unlimited-cash-rewards",
                "bofa-unlimited-cash-rewards-secured",
                "capital-one-platinum",
                "capital-one-platinum-secured",
                "capital-one-quicksilver",
                "capital-one-quicksilver-one",
                "capital-one-quicksilver-secured",
                "capital-one-savor",
                "capital-one-savor-one",
                "capital-one-venture",
                "capital-one-venture-one",
                "capital-one-venture-x",
                "chase-freedom-rise",
                "chase-freedom-unlimited",
                "chase-sapphire-preferred",
                "chase-sapphire-reserve",
                "chase-slate-edge",
                "citi-diamond-preferred",
                "citi-secured",
                "citi-strata",
                "citi-strata-elite",
                "citi-strata-premier",
                "discover-it-cash-back",
                "discover-it-chrome",
                "discover-it-miles",
                "discover-it-secured",
                "discover-it-student-cash-back",
                "discover-it-student-chrome",
                "us-bank-altitude-connect",
                "us-bank-altitude-go",
                "us-bank-altitude-go-secured",
                "us-bank-cash-plus",
                "us-bank-cash-plus-secured",
                "us-bank-secured",
                "us-bank-shield",
                "us-bank-smartly",
                "us-bank-split",
                "wells-fargo-active-cash",
                "wells-fargo-autograph",
                "wells-fargo-autograph-journey",
                "wells-fargo-reflect",
            }
        ),
    ),
}

# The 47 co-brand cards (airline, hotel and store), bar the two IHG cards re-read on Dec 31. Re-read
# in full before the review interval is shortened for fee-carrying cards, so none starts overdue.
# Southwest's program changed on Jan 1, 2027, and Capital One's partner cards keep their printed
# rates until the February reset.
COBRAND_2027_01: dict[str, tuple[str, frozenset[str]]] = {
    "0cbf05e18e22a695604a0b03cc685c93aeee9f63": (
        "2027-01-01",
        frozenset(
            {
                "amex-delta-skymiles-blue",
                "amex-delta-skymiles-gold",
                "amex-delta-skymiles-platinum",
                "amex-delta-skymiles-reserve",
                "amex-hilton-honors",
                "amex-hilton-honors-aspire",
                "amex-hilton-honors-surpass",
                "amex-marriott-bonvoy-bevy",
                "amex-marriott-bonvoy-brilliant",
                "capital-one-bass-pro-cabelas-club",
                "capital-one-bjs-one",
                "capital-one-bjs-one-plus",
                "capital-one-key-rewards",
                "capital-one-kohls-rewards",
                "capital-one-rei-co-op",
                "capital-one-tmobile",
                "chase-amazon-prime-visa",
                "chase-disney-premier",
                "chase-marriott-bonvoy-bold",
                "chase-marriott-bonvoy-boundless",
                "chase-southwest-rapid-rewards-plus",
                "chase-southwest-rapid-rewards-premier",
                "chase-southwest-rapid-rewards-priority",
                "chase-united-club-infinite",
                "chase-united-explorer",
                "chase-united-quest",
                "chase-world-of-hyatt",
                "citi-aadvantage-executive",
                "citi-aadvantage-globe",
                "citi-aadvantage-mileup",
                "citi-aadvantage-platinum-select",
                "citi-att-points-plus",
                "citi-best-buy-visa",
                "citi-bloomingdales",
                "citi-costco-anywhere-visa",
                "citi-dillards",
                "citi-exxonmobil-smart-card-plus",
                "citi-goodyear",
                "citi-home-depot-consumer",
                "citi-llbean",
                "citi-macys",
                "citi-tractor-supply",
                "citi-wayfair",
                "wells-fargo-choice-privileges",
                "wells-fargo-choice-privileges-select",
                "wells-fargo-one-key",
                "wells-fargo-one-key-plus",
            }
        ),
    ),
}

# The REI card held "lounge_access" twice after the co-brand refresh: the checked "none", and
# below it an older null that won. Removing the null changed a served fact, so the card is
# recorded again against the commit that fixed it. The check is the same one, on 2027-01-01.
COBRAND_2027_01_REI: dict[str, tuple[str, frozenset[str]]] = {
    "2ec73e73c304186d9caa565caf3aadab93d912aa": (
        "2027-01-01",
        frozenset({"capital-one-rei-co-op"}),
    ),
}

LEDGER = {
    **BACKFILL,
    **NOVEMBER_2026,
    **OWNER_CHECKS,
    **RETAIL_2026_11,
    **CITI_APR_2026_11,
    **US_BANK_2026_12,
    **YEAR_END_2026,
    **CITI_2026_12,
    **PROPRIETARY_2027_01,
    **COBRAND_2027_01,
    **COBRAND_2027_01_REI,
}

# Only the September backfill used issuer-level evidence; every November record cites a card diff.
ISSUER_PASS_CARDS = frozenset(
    {
        "bofa-unlimited-cash-rewards-secured",
        "capital-one-platinum-secured",
        "capital-one-platinum",
        "chase-freedom-flex",
        "chase-freedom-unlimited",
        "chase-sapphire-reserve",
        "chase-slate-edge",
        "citi-double-cash",
        "citi-secured",
        "citi-strata-premier",
    }
)

REGENERATE = (
    "A card's facts changed after it was verified. Record a new verification in "
    "backend/data/refresh/<id>.json with evidence, today's date and facts_sha256, or set "
    "last_verified_ok_at and verification to null. Never just update the hash."
)


def _cards() -> dict[str, dict]:
    cards = {}
    for path in CARDS_DIR.glob("**/*.json"):
        if "staging" not in path.parts:
            card = json.loads(path.read_text())
            cards[card["id"]] = card
    return cards


def _sidecars() -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text()) for p in REFRESH_DIR.glob("*.json")}


def test_sidecar_stems_equal_card_ids_both_ways():
    assert set(_sidecars()) == set(_cards())


@pytest.mark.parametrize("card_id", sorted(_sidecars()))
def test_every_sidecar_validates_strictly(card_id):
    state = VerificationState.model_validate(_sidecars()[card_id])
    assert state.card_id == card_id


def test_ledger_shape_matches_the_recorded_refresh():
    assert len(BACKFILL) == 7
    assert sum(len(ids) for _, ids in BACKFILL.values()) == 86
    assert len(NOVEMBER_2026) == 10
    november = [cid for _, ids in NOVEMBER_2026.values() for cid in ids]
    assert len(november) == len(set(november)) == 89
    assert len(frozenset().union(*(ids for _, ids in RETAIL_2026_11.values()))) == 20
    verified = {cid for cid, s in _sidecars().items() if s["verification"]}
    assert len(verified) == 109
    assert set(_sidecars()) - verified == set()


def test_a_ledger_date_cannot_be_borrowed():
    checked = 0
    for card_id, sidecar in _sidecars().items():
        record = sidecar["verification"]
        if record:
            assert record["evidence"].removeprefix("git:") in LEDGER, card_id
            checked += 1
            when, ids = LEDGER[record["evidence"].removeprefix("git:")]
            assert card_id in ids, f"{card_id} cites evidence that does not cover it"
            assert sidecar["last_verified_ok_at"] == when
    assert checked == 109, "the ledger must match the sidecars, or this test proves nothing"


def test_no_ledger_entry_is_a_placeholder():
    """A record is written before the commit it cites exists, so a stand-in SHA holds its place
    until then. Nothing else would notice one that was never swapped for the real commit."""
    assert len(LEDGER) >= 22, "the ledger is missing, so this proves nothing"
    for sha in LEDGER:
        assert len(set(sha)) > 4, f"{sha} is not a real commit"


def test_a_backfilled_date_is_superseded_only_by_a_later_one():
    """Null is allowed: it is the honest state after a factual edit, per the digest pin."""
    sidecars = _sidecars()
    for sha, (when, ids) in BACKFILL.items():
        for card_id in ids:
            sidecar = sidecars[card_id]
            record = sidecar["verification"]
            if record and record["evidence"] != f"git:{sha}":
                assert sidecar["last_verified_ok_at"] > when, card_id


def test_issuer_pass_labels_match_the_ledger():
    for card_id, sidecar in _sidecars().items():
        record = sidecar["verification"]
        if record:
            backfilled = record["evidence"].removeprefix("git:") in BACKFILL
            expected = "issuer_pass" if backfilled and card_id in ISSUER_PASS_CARDS else "card"
            assert record["evidence_scope"] == expected, card_id


def test_card_facts_still_match_what_was_verified():
    cards = _cards()
    for card_id, sidecar in _sidecars().items():
        record = sidecar["verification"]
        if record:
            assert record["facts_sha256"] == facts_digest(cards[card_id]), (
                f"{card_id}: {REGENERATE}"
            )


def test_no_date_in_the_future():
    today = datetime.now(timezone.utc).date()
    for sidecar in _sidecars().values():
        when = sidecar["last_verified_ok_at"]
        assert when is None or date.fromisoformat(when) <= today


def test_no_em_dash_in_any_note():
    for sidecar in _sidecars().values():
        if sidecar["verification"]:
            assert "\u2014" not in sidecar["verification"]["note"]


def test_facts_digest_ignores_editorial_fields_only():
    card = _cards()["amex-gold"]
    base = facts_digest(card)

    edited = json.loads(json.dumps(card))
    edited["verdict"]["text"] = "Reworded"
    edited["effective_cost"] = "Reworded"
    edited["credits"][0]["tips"] = ["Reworded"]
    edited["credits"][0]["default_value"] = 1
    assert facts_digest(edited) == base

    for field, value in (("annual_fee", 1), ("variable_apr", "1%"), ("rental_note", "x")):
        changed = json.loads(json.dumps(card))
        changed[field] = value
        assert facts_digest(changed) != base, field

    changed = json.loads(json.dumps(card))
    changed["credits"][0]["max_annual"] += 1
    assert facts_digest(changed) != base


def test_digest_covers_every_card_field_not_excluded():
    excluded = {
        "verdict",
        "effective_cost",
        "accent_color",
        "timeline",
        "official_url",
        "is_affiliate_link",
        "welcome_bonus",
    }
    assert excluded <= set(Card.model_fields)


VALID_RECORD = {
    "evidence": "pr:42",
    "evidence_scope": "card",
    "facts_sha256": "a" * 64,
    "documents": [],
    "not_checked": [],
    "note": "Checked.",
}


@pytest.mark.parametrize(
    "contents",
    [
        b"",
        b'{"card_id": "x-card", "last_verified',
        b"[]",
        b'{"card_id": "x-card"}',
        json.dumps(
            {"card_id": "x-card", "last_verified_ok_at": "2999-01-01", "verification": VALID_RECORD}
        ).encode(),
        json.dumps(
            {"card_id": "x-card", "last_verified_ok_at": "2026-09-05", "verification": None}
        ).encode(),
        json.dumps(
            {"card_id": "other", "last_verified_ok_at": "2026-09-05", "verification": VALID_RECORD}
        ).encode(),
        json.dumps(
            {
                "card_id": "x-card",
                "last_verified_ok_at": "2026-09-05",
                "verification": {**VALID_RECORD, "facts_sha256": "b" * 64},
            }
        ).encode(),
        json.dumps(
            {
                "card_id": "x-card",
                "last_verified_ok_at": "2026-09-05",
                "verification": VALID_RECORD,
                "extra": 1,
            }
        ).encode(),
    ],
)
def test_hostile_files_degrade_to_a_null_date(tmp_path, contents):
    (tmp_path / "x-card.json").write_bytes(contents)
    states = load_all(["x-card"], {"x-card": "a" * 64}, directory=tmp_path)
    assert states["x-card"] == degraded("x-card")
    assert states["x-card"].last_verified_ok_at is None


def test_a_missing_file_degrades_and_a_good_one_loads(tmp_path):
    good = {"card_id": "good", "last_verified_ok_at": "2026-09-05", "verification": VALID_RECORD}
    (tmp_path / "good.json").write_text(json.dumps(good))
    states = load_all(["good", "gone"], {"good": "a" * 64, "gone": "a" * 64}, directory=tmp_path)
    assert states["good"].last_verified_ok_at == date(2026, 9, 5)
    assert states["gone"].last_verified_ok_at is None


@pytest.mark.parametrize(
    "bad",
    [
        {"evidence": "git:abc"},
        {"evidence": "pr:0"},
        {"evidence_scope": "guess"},
        {"not_checked": ["insurance", "insurance"]},
        {"not_checked": ["unknown_section"]},
        {"note": ""},
        {"documents": [{"kind": "product_page", "url": "http://insecure.example"}]},
    ],
)
def test_record_rules(bad):
    with pytest.raises(ValidationError):
        VerificationState.model_validate(
            {
                "card_id": "x-card",
                "last_verified_ok_at": "2026-09-05",
                "verification": {**VALID_RECORD, **bad},
            }
        )
