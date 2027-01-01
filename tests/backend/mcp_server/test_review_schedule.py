"""How long a check is relied on comes from the card itself: a fee or a large credit, monthly."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from backend.mcp_server import contract
from backend.mcp_server.snapshot import review_due_on, review_interval_days
from backend.models import Card
from backend.refresh.state import VerificationState

ROOT = Path(__file__).parents[3] / "backend" / "data"


def _card(card_id: str) -> Card:
    return Card.model_validate_json(next((ROOT / "cards").glob(f"**/{card_id}.json")).read_text())


def _catalog() -> list[Card]:
    paths = (ROOT / "cards").glob("**/*.json")
    return [Card.model_validate_json(p.read_text()) for p in paths if "staging" not in p.parts]


def _state(card_id: str) -> VerificationState:
    return VerificationState.model_validate_json((ROOT / "refresh" / f"{card_id}.json").read_text())


@pytest.fixture
def plain() -> Card:
    """A card with no fee, no credits and no intro APR, so each test adds exactly one thing."""
    card = _card("capital-one-platinum")
    assert card.annual_fee == 0 and not card.credits
    assert card.intro_apr_purchases is None and card.intro_apr_balance_transfers is None
    return card


def _credit(max_annual: int, removed: bool = False):
    credit = _card("chase-sapphire-reserve").credits[0]
    return credit.model_copy(update={"max_annual": max_annual, "removed": removed})


def _intro():
    return _card("wells-fargo-active-cash").intro_apr_purchases


def test_a_card_with_nothing_that_moves_is_relied_on_for_180_days(plain):
    assert review_interval_days(plain) == 180


def test_any_annual_fee_means_30_days(plain):
    assert review_interval_days(plain.model_copy(update={"annual_fee": 1})) == 30
    assert review_interval_days(plain.model_copy(update={"annual_fee": 895})) == 30


def test_a_credit_of_100_dollars_means_30_days_and_99_means_90(plain):
    assert review_interval_days(plain.model_copy(update={"credits": [_credit(100)]})) == 30
    assert review_interval_days(plain.model_copy(update={"credits": [_credit(99)]})) == 90
    assert review_interval_days(plain.model_copy(update={"credits": [_credit(1)]})) == 90


def test_an_intro_apr_on_either_side_means_90_days(plain):
    assert review_interval_days(plain.model_copy(update={"intro_apr_purchases": _intro()})) == 90
    transfers = plain.model_copy(update={"intro_apr_balance_transfers": _intro()})
    assert review_interval_days(transfers) == 90


def test_a_removed_credit_counts_for_nothing(plain):
    ended = plain.model_copy(update={"credits": [_credit(500, removed=True)]})
    assert review_interval_days(ended) == 180
    mixed = plain.model_copy(update={"credits": [_credit(500, removed=True), _credit(40)]})
    assert review_interval_days(mixed) == 90


def test_a_card_closed_to_new_applicants_stays_at_180_days_whatever_it_carries(plain):
    closed = plain.model_copy(
        update={"annual_fee": 150, "credits": [_credit(219)], "open_to_new_applicants": False}
    )
    assert review_interval_days(closed) == 180
    assert review_interval_days(closed.model_copy(update={"open_to_new_applicants": True})) == 30


def test_amex_green_is_closed_so_its_owner_check_is_not_overdue_after_30_days():
    """It carries a $150 fee and a $219 credit, and its only check is the owner's, in a browser,
    on 2026-11-08. At 30 days it would have come due on 2026-12-08 and shown as overdue after."""
    green = _card("amex-green")
    assert green.annual_fee > 0 and not green.open_to_new_applicants
    assert review_interval_days(green) == 180
    assert review_due_on(_state("amex-green"), green) == date(2027, 5, 7)


def test_the_three_intervals_are_the_published_ones():
    assert contract.REVIEW_DAYS_WITH_A_FEE_OR_LARGE_CREDIT == 30
    assert contract.REVIEW_DAYS_WITH_AN_INTRO_APR_OR_SMALL_CREDIT == 90
    assert contract.REVIEW_DAYS_OTHERWISE == 180
    assert contract.LARGE_CREDIT_DOLLARS == 100


def test_every_card_in_the_catalog_lands_in_a_tier_and_every_tier_is_used():
    tiers = {card.id: review_interval_days(card) for card in _catalog()}
    assert set(tiers.values()) == {30, 90, 180}
    # Spot checks, one per reason a card is in its tier.
    assert tiers["amex-platinum"] == 30  # an annual fee
    assert tiers["chase-ihg-one-rewards-traveler"] == 30  # no fee, but a credit of $100 or more
    assert tiers["wells-fargo-active-cash"] == 90  # no fee, an intro APR
    assert tiers["us-bank-altitude-connect"] == 90  # no fee, a small credit
    assert tiers["capital-one-platinum"] == 180


def test_no_review_date_is_later_than_the_cards_own_interval():
    for card in _catalog():
        state = _state(card.id)
        if state.last_verified_ok_at is None:
            continue
        latest = state.last_verified_ok_at + timedelta(days=review_interval_days(card))
        assert review_due_on(state, card) <= latest, card.id


def test_adding_a_fee_to_a_card_pulls_its_review_date_in(plain):
    state = _state(plain.id)
    assert state.last_verified_ok_at == date(2027, 1, 1)
    assert review_due_on(state, plain) == date(2027, 6, 30)
    assert review_due_on(state, plain.model_copy(update={"annual_fee": 95})) == date(2027, 1, 31)
