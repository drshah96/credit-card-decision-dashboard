"""review_due_on stops at a card's first served end date, so no ended term is vouched for."""

from datetime import date
from pathlib import Path

import pytest

from backend.mcp_server.end_dates import (
    CHANGE_PHRASE,
    DATED_PHRASE,
    dates_in,
    earliest_end,
    served_text,
)
from backend.models import Card

from .conftest import UNVERIFIED_CARD, connect, structured

CARDS_DIR = Path(__file__).parents[3] / "backend" / "data" / "cards"
CHECKED = date(2026, 11, 7)


def _cards() -> list[Card]:
    paths = CARDS_DIR.glob("**/*.json")
    return [Card.model_validate_json(p.read_text()) for p in paths if "staging" not in p.parts]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Travel through Dec 31, 2026, then only airline tickets", date(2026, 12, 31)),
        ("Activate by then, through June 22, 2027.", date(2027, 6, 22)),
        ("Lyft (through Sep 2027)", date(2027, 9, 30)),
        ("$50 × 2 · thru 6/30/2027", date(2027, 6, 30)),
        ("$250 back · thru 12/31/26", date(2026, 12, 31)),
        ("Activate by December 31, 2026 to keep it", date(2026, 12, 31)),
        ("when your balance reaches 130,000 TQPs by Dec 31, 2027", date(2027, 12, 31)),
        ("reach it by 12/31/27", date(2027, 12, 31)),
        ("apply by March 2027", date(2027, 3, 31)),
        ("Plan on both ending Dec 31, 2027", date(2027, 12, 31)),
        ("runs from activation to Dec 31, 2029", date(2029, 12, 31)),
        ("activated 09/01/2026 to 12/31/2027", date(2027, 12, 31)),
        ("through December 31st, 2027", date(2027, 12, 31)),
        ("activate by December 31st, 2027", date(2027, 12, 31)),
        ("Partner perks (through 2027)", date(2027, 12, 31)),
        ("running through the Dec 31, 2027 promo window", date(2027, 12, 31)),
        ("Redeemable through Nov 30, 2026.", date(2026, 11, 30)),
        ("1.5¢ on Chase Travel until Oct 26, 2027", date(2027, 10, 26)),
        ("Quarterly rotating category. This quarter (Q4): dining", date(2026, 12, 31)),
        ("From the first card anniversary on or after January 1, 2027, this", date(2027, 1, 1)),
        ("and Fine Hotels + Resorts joins them from Jan 1, 2027.", date(2027, 1, 1)),
        ("starting Mar 2027, the credit is monthly", date(2027, 3, 1)),
        ("Starting in 2027, the rate drops to 2×", date(2027, 1, 1)),
        ("Discover dropped it at the end of February 2018", date(2018, 2, 28)),
    ],
)
def test_each_phrasing_in_the_catalog_reads_as_its_end_date(text, expected):
    assert dates_in(text, CHECKED) == [expected]


def test_a_quarter_already_over_at_the_check_rolls_to_next_year():
    assert dates_in("This quarter (Q1): gas", date(2026, 11, 7)) == [date(2027, 3, 31)]


def test_text_without_an_end_date_has_none():
    assert dates_in("Restaurants worldwide (up to $50k/yr, then 1×)", CHECKED) == []
    assert dates_in("Launched in 2019 and refreshed since", CHECKED) == []
    # "from" counts only with a date right after it.
    assert dates_in("sits at 0.75¢/point (cut from 1¢ in Aug 2025)", CHECKED) == []
    assert dates_in("(doubled from 1,500 in the July 2025 refresh)", CHECKED) == []
    # "by" counts only with a month and a year right after it.
    assert dates_in("unlocked by spending $15,000 in 2027", CHECKED) == []
    assert dates_in("They post by March 1 each year", CHECKED) == []
    assert dates_in("issued by Citi since 2024", CHECKED) == []
    # "to" counts only the same way, so a range of rates is not a range of dates.
    assert dates_in("the rate went from 3× to 4× in 2025", CHECKED) == []
    assert dates_in("up to $500 a year through statement credits", CHECKED) == []


def test_past_quarters_in_freedom_flexs_real_note_never_make_it_overdue():
    """The note names the quarter just gone ("Q4 2026 was grocery stores...") and the ones still
    to come. None may read as a date, or the card would show as overdue the day it was checked.
    The only quarter that counts is the one in the earn rate, "This quarter (Q1)"."""
    card = next(c for c in _cards() if c.id == "chase-freedom-flex")
    assert "Q4 2026 was" in card.earn_note
    assert dates_in(card.earn_note, CHECKED) == []
    assert earliest_end(card, CHECKED) == date(2027, 3, 31)


def test_the_sapphire_reserve_wording_that_went_unread_is_read_now():
    """The hotel credit that ran "through 12/31/26" and the Apple TV offer to "activate by December
    31, 2026" both ended with nobody told, because neither phrasing was a date to the parser."""
    assert dates_in("$250 back on prepaid stays through 12/31/26", CHECKED) == [date(2026, 12, 31)]
    assert dates_in("activate by December 31, 2026", CHECKED) == [date(2026, 12, 31)]
    for phrase in ("through 12/31/26", "by December 31, 2026", "by 12/31/26"):
        assert DATED_PHRASE.search(phrase), phrase


@pytest.mark.parametrize("text", ["thru 13/31/26", "by February 30, 2027", "through Feb 30, 2027"])
def test_a_date_that_cannot_exist_is_no_date_and_never_raises(text):
    """A typo like this in a card used to raise inside every response that served the card."""
    assert dates_in(text, CHECKED) == []
    assert DATED_PHRASE.search(text), "the wording test would still name the card"


@pytest.mark.parametrize(
    "text",
    ["through 12-31-27", "thru 12/31/'27", "through 12/31", "by December 31 of 2027"],
)
def test_the_guard_flags_dated_wording_the_parser_cannot_read(text):
    """The guard is looser than the parser. If it only matched what the parser reads, the test
    built on it could never fail."""
    assert dates_in(text, CHECKED) == []
    assert DATED_PHRASE.search(text)


def test_no_dated_wording_in_served_text_escapes_the_parser():
    checked = 0
    for card in _cards():
        for text in served_text(card):
            for phrase in DATED_PHRASE.finditer(text):
                checked += 1
                assert dates_in(phrase.group(0), CHECKED), (card.id, phrase.group(0))
    assert checked >= 30, "the catalog's dated terms are missing, so this proves nothing"


def test_no_change_date_wording_escapes_the_parser():
    checked = 0
    for card in _cards():
        for text in served_text(card):
            for phrase in CHANGE_PHRASE.finditer(text):
                checked += 1
                assert dates_in(phrase.group(0), CHECKED), (card.id, phrase.group(0))
    assert checked >= 5, "the catalog's change dates are missing, so this proves nothing"


def test_earlier_dates_never_shorten_a_check():
    card = next(c for c in _cards() if c.id == "chase-freedom-flex")
    assert earliest_end(card, date(2027, 2, 1)) > date(2027, 2, 1)


@pytest.mark.parametrize(
    ("card_id", "verified", "due"),
    [
        # The rotating quarter ends on March 31. An end date is never moved to the 1st.
        ("chase-freedom-flex", "2026-12-31", "2027-03-31"),
        ("discover-it-cash-back", "2027-01-01", "2027-03-31"),
        # A fee or a $100 credit: 30 days, then the first of the month.
        ("chase-ihg-one-rewards-premier", "2026-12-31", "2027-02-01"),
        ("chase-ihg-one-rewards-traveler", "2026-12-31", "2027-02-01"),
        ("amex-platinum", "2026-12-31", "2027-02-01"),
        ("bilt-obsidian", "2026-12-31", "2027-02-01"),
        ("bilt-palladium", "2026-12-31", "2027-02-01"),
        ("amex-gold", "2027-01-01", "2027-02-01"),
        ("chase-sapphire-reserve", "2027-01-01", "2027-02-01"),
        # No fee, but an intro APR or a small credit: 90 days, which lands on a 1st already.
        ("us-bank-altitude-connect", "2027-01-01", "2027-04-01"),
        # Neither: 180 days, then the first of the month.
        ("us-bank-split", "2027-01-01", "2027-07-01"),
        ("bilt-blue", "2026-12-31", "2027-07-01"),
        # A financing offer "valid through May 1, 2027" cuts 180 days short.
        ("citi-wayfair", "2027-01-01", "2027-05-01"),
    ],
)
async def test_review_due_on_stops_at_the_first_served_end_date(snapshot, card_id, verified, due):
    async with connect(snapshot) as client:
        data = structured(await client.call_tool("get_card", {"card_id": card_id}))
    assert data["provenance"]["verified_on"] == verified
    assert data["provenance"]["review_due_on"] == due


@pytest.mark.parametrize(
    ("today", "overdue"),
    [(date(2027, 3, 31), False), (date(2027, 4, 1), True)],
)
async def test_review_overdue_is_worked_out_per_request(snapshot, monkeypatch, today, overdue):
    """The snapshot is built once at boot, and keep-warm can keep it alive for weeks, so the
    flag must come from the date of the request, not the date the server started."""
    from backend.mcp_server import projections

    monkeypatch.setattr(projections, "today", lambda: today)
    async with connect(snapshot) as client:
        flex = structured(await client.call_tool("get_card", {"card_id": "chase-freedom-flex"}))
        plain = structured(await client.call_tool("get_card", {"card_id": "capital-one-platinum"}))
        found = structured(await client.call_tool("find_cards", {"query": "freedom flex"}))
    assert flex["provenance"]["review_due_on"] == "2027-03-31"
    assert flex["provenance"]["review_overdue"] is overdue
    assert found["cards"][0]["provenance"]["review_overdue"] is overdue
    assert plain["provenance"]["review_due_on"] == "2027-07-01"
    assert plain["provenance"]["review_overdue"] is False


async def test_a_card_with_no_check_is_never_overdue(unverified_snapshot):
    async with connect(unverified_snapshot) as client:
        data = structured(await client.call_tool("get_card", {"card_id": UNVERIFIED_CARD}))
    assert data["provenance"]["review_due_on"] is None
    assert data["provenance"]["review_overdue"] is False
