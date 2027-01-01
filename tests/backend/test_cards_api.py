import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.models import Card
from backend.refresh import catalog
from backend.services.cards import _has_lounge_access

client = TestClient(app)

# Derived from the same files the seed script globs, so adding a card can't
# be forgotten here (adding Discover's six required remembering to extend a
# 115-entry hand list — issue #154). The guard below keeps a broken glob from
# silently turning this suite into "asserts the API returns nothing".
CARD_IDS = [
    json.loads(p.read_text())["id"]
    for p in sorted(
        (Path(__file__).parent.parent.parent / "backend" / "data" / "cards").glob("**/*.json")
    )
    if "staging" not in p.parts
]
assert len(CARD_IDS) >= 100, "card catalog glob found almost nothing — path broken?"


def test_list_cards_returns_all_cards() -> None:
    response = client.get("/api/cards")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == len(CARD_IDS)
    ids = [c["id"] for c in data]
    assert set(ids) == set(CARD_IDS)


def test_list_cards_summary_shape() -> None:
    response = client.get("/api/cards")
    card = response.json()[0]
    assert "id" in card
    assert "name" in card
    assert "annual_fee" in card
    assert "verdict" in card
    assert "total_easy_credits" in card
    assert "total_max_credits" in card
    assert "categories" in card
    # Full card fields must NOT be in summary
    assert "credits" not in card
    assert "insurance" not in card
    assert "timeline" not in card
    assert "earn_rates" not in card


def test_summary_categories_match_full_detail_earn_rates() -> None:
    """CardSummary.categories is a lightweight {category, multiplier, is_base}
    projection of the full Card's earn_rates — not the full EarnRate objects
    (no emoji/highlight) — so a catalog-wide filter/rank feature can read it
    without fetching full detail for every card. is_base is kept (unlike
    emoji/highlight) since it's the only reliable way to identify a card's
    flat "everything else" rate from summary data alone."""
    card_id = "amex-gold"
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == card_id)
    detail = client.get(f"/api/cards/{card_id}").json()

    assert summary["categories"] == [
        {"category": r["category"], "multiplier": r["multiplier"], "is_base": r["is_base"]}
        for r in detail["earn_rates"]
    ]
    for cat in summary["categories"]:
        assert set(cat.keys()) == {"category", "multiplier", "is_base"}


def test_summary_best_cpp_matches_max_of_full_detail_redemption_options() -> None:
    """CardSummary.best_cpp is the highest cents-per-point across the full
    Card's redemption_options — lets a catalog-wide ranking feature compare
    cards' effective earn rate (multiplier x best_cpp) without fetching full
    detail for every card just to read redemption options."""
    card_id = "chase-sapphire-reserve"
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == card_id)
    detail = client.get(f"/api/cards/{card_id}").json()

    assert summary["best_cpp"] == max(o["cpp"] for o in detail["points"]["redemption_options"])


def test_summary_best_cpp_is_zero_when_no_redemption_options() -> None:
    """A card with no redemption_options at all (e.g. a no-rewards product)
    shouldn't error — best_cpp falls back to 0.0 rather than crashing on an
    empty max()."""
    for card in client.get("/api/cards").json():
        detail = client.get(f"/api/cards/{card['id']}").json()
        if not detail["points"]["redemption_options"]:
            assert card["best_cpp"] == 0.0
            return
    pytest.skip("no card in the current catalog has zero redemption options")


def test_secured_variant_id_on_primary_card() -> None:
    """An unsecured card with an identical-benefits secured counterpart (e.g.
    us-bank-cash-plus / us-bank-cash-plus-secured) carries secured_variant_id
    pointing at it, on both the summary and full-detail payload — this is
    what listing surfaces use to hide the secured twin in its favor."""
    card_id, secured_id = "us-bank-cash-plus", "us-bank-cash-plus-secured"
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == card_id)
    detail = client.get(f"/api/cards/{card_id}").json()

    assert summary["secured_variant_id"] == secured_id
    assert detail["secured_variant_id"] == secured_id
    # The primary card is never itself "the secured one" of something else.
    assert summary["is_secured_variant_of"] is None
    assert detail["is_secured_variant_of"] is None


def test_is_secured_variant_of_on_secured_card() -> None:
    """The reverse of the above: the secured card's own summary/detail carry
    is_secured_variant_of pointing back at the unsecured primary it's hidden
    in favor of — this field is never stored in that card's own JSON, it's
    computed server-side by reverse lookup."""
    card_id, primary_id = "us-bank-cash-plus-secured", "us-bank-cash-plus"
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == card_id)
    detail = client.get(f"/api/cards/{card_id}").json()

    assert summary["is_secured_variant_of"] == primary_id
    assert detail["is_secured_variant_of"] == primary_id
    # The secured card doesn't itself have a secured variant.
    assert summary["secured_variant_id"] is None
    assert detail["secured_variant_id"] is None


def test_standalone_secured_cards_have_no_pairing() -> None:
    """citi-secured and us-bank-secured have no unsecured counterpart in the
    catalog at all — both pairing fields should stay null for them, same as
    any ordinary card with no secured/unsecured relationship."""
    for card_id in ("citi-secured", "us-bank-secured"):
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["secured_variant_id"] is None
        assert detail["is_secured_variant_of"] is None


def test_capital_one_quicksilver_secured_not_paired() -> None:
    """capital-one-quicksilver-secured isn't wired up as a pair with the
    unsecured Quicksilver, so both stay listed. Their earn rates match today."""
    detail = client.get("/api/cards/capital-one-quicksilver-secured").json()
    assert detail["is_secured_variant_of"] is None
    unsecured = client.get("/api/cards/capital-one-quicksilver").json()
    assert unsecured["secured_variant_id"] is None


def test_points_pool_id_shared_by_chase_ultimate_rewards_transfer_cards() -> None:
    """Freedom Flex/Unlimited (flat 1cpp alone) share a pool id with Sapphire
    Preferred/Reserve (the accounts that unlock transfer-partner value) —
    both on the summary list and full detail, since the Top Pick page's My
    Cards ranking reads this off the summary alone."""
    poolable = (
        "chase-freedom-flex",
        "chase-freedom-unlimited",
        "chase-sapphire-preferred",
        "chase-sapphire-reserve",
    )
    summaries = {c["id"]: c for c in client.get("/api/cards").json()}
    pool_ids = set()
    for card_id in poolable:
        assert summaries[card_id]["points_pool_id"] is not None
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["points_pool_id"] == summaries[card_id]["points_pool_id"]
        pool_ids.add(summaries[card_id]["points_pool_id"])
    assert len(pool_ids) == 1, "all four cards must share the exact same pool id"


def test_points_pool_id_null_for_documented_non_poolable_ultimate_rewards_cards() -> None:
    """chase-freedom-rise and chase-amazon-prime-visa are also technically
    Ultimate Rewards under the hood, but each card's own points.note
    explicitly says it can't be moved into a premium account — regression
    guard against ever including them by loosely matching on currency name
    instead of the hand-verified pair list."""
    for card_id in ("chase-freedom-rise", "chase-amazon-prime-visa"):
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["points_pool_id"] is None


def test_points_pool_id_null_for_amex_membership_rewards_cards() -> None:
    """Amex MR cards (Gold/Green/Platinum) already list transfer-partner cpp
    as their own best redemption option independently — no pooling gap to
    model, so none of them should carry a points_pool_id."""
    for card_id in ("amex-gold", "amex-green", "amex-platinum"):
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["points_pool_id"] is None


def test_points_pool_receiver_only_true_for_the_premium_accounts() -> None:
    """Only the card whose own account a pooled balance actually redeems
    through is a receiver — Sapphire Preferred/Reserve and Strata Premier/
    Elite. The feeder cards (which only reach full value once pooled with
    one of these) must stay false, not just non-null pool ids, so a ranking
    can't mistake a feeder for a valid boost source."""
    receivers = (
        "chase-sapphire-preferred",
        "chase-sapphire-reserve",
        "citi-strata-premier",
        "citi-strata-elite",
    )
    feeders = (
        "chase-freedom-flex",
        "chase-freedom-unlimited",
        "citi-double-cash",
        "citi-strata",
    )
    summaries = {c["id"]: c for c in client.get("/api/cards").json()}
    for card_id in receivers:
        assert summaries[card_id]["points_pool_receiver"] is True
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["points_pool_receiver"] is True
    for card_id in feeders:
        assert summaries[card_id]["points_pool_receiver"] is False
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["points_pool_receiver"] is False


def test_points_pool_id_shared_by_citi_thankyou_points_transfer_cards() -> None:
    """Double Cash (flat 1cpp alone) and plain Strata (1.2cpp, reduced
    transfer ratio) share a pool id with Strata Premier/Elite (the accounts
    that unlock full 1:1 transfer-partner value) — confirmed via each
    card's own points.note, not inferred from the shared 'ThankYou Points'
    currency name alone (citi-att-points-plus also earns ThankYou Points but
    its own note says explicitly it has no transfer-partner access and never
    mentions pooling, so it's correctly excluded — see the next test)."""
    poolable = (
        "citi-double-cash",
        "citi-strata",
        "citi-strata-premier",
        "citi-strata-elite",
    )
    summaries = {c["id"]: c for c in client.get("/api/cards").json()}
    pool_ids = set()
    for card_id in poolable:
        assert summaries[card_id]["points_pool_id"] is not None
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["points_pool_id"] == summaries[card_id]["points_pool_id"]
        pool_ids.add(summaries[card_id]["points_pool_id"])
    assert len(pool_ids) == 1, "all four cards must share the exact same pool id"
    # And it must be a genuinely different pool than Chase's — pooling only
    # happens within the same issuer's rewards program in real life.
    chase_pool = client.get("/api/cards/chase-sapphire-reserve").json()["points_pool_id"]
    assert pool_ids != {chase_pool}


def test_points_pool_id_null_for_citi_att_points_plus() -> None:
    """citi-att-points-plus also earns 'ThankYou® Points' currency, but its
    own points.note explicitly says base-tier ThankYou Points have no
    transfer-partner access and never mentions pooling/linking — regression
    guard against ever including it by matching on currency name alone."""
    detail = client.get("/api/cards/citi-att-points-plus").json()
    assert detail["points_pool_id"] is None


@pytest.mark.parametrize("card_id", CARD_IDS)
def test_get_card_detail(card_id: str) -> None:
    response = client.get(f"/api/cards/{card_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == card_id
    assert "credits" in data
    assert "insurance" in data
    assert "timeline" in data
    # These cards have no rewards program at all (pure APR/credit-access/
    # financing products) — every other card earns something.
    NO_REWARDS_CARDS = (
        "chase-slate-edge",
        "capital-one-platinum",
        "capital-one-platinum-secured",
        "citi-diamond-preferred",
        "citi-simplicity",
        "citi-secured",
        "citi-home-depot-consumer",
        "citi-goodyear",
        "us-bank-split",
        "us-bank-secured",
        "bofa-bankamericard",
        "bofa-bankamericard-secured",
        "wells-fargo-reflect",
    )
    if card_id not in NO_REWARDS_CARDS:
        assert len(data["earn_rates"]) > 0


def test_get_card_not_found() -> None:
    response = client.get("/api/cards/nonexistent")
    assert response.status_code == 404


def test_bulk_card_detail_matches_individual_fetches() -> None:
    """The bulk endpoint (used by IssuerCardsPage to fetch a whole lineup in
    one request instead of fanning out into one request per card) must return
    byte-for-byte the same payload per card as the single-card endpoint."""
    ids = ["amex-platinum", "chase-sapphire-preferred", "citi-double-cash"]
    response = client.get("/api/cards/detail", params={"ids": ",".join(ids)})
    assert response.status_code == 200
    bulk_by_id = {c["id"]: c for c in response.json()}
    assert set(bulk_by_id) == set(ids)
    for card_id in ids:
        assert bulk_by_id[card_id] == client.get(f"/api/cards/{card_id}").json()


def test_bulk_card_detail_missing_ids_param_returns_empty_list() -> None:
    response = client.get("/api/cards/detail")
    assert response.status_code == 200
    assert response.json() == []


def test_bulk_card_detail_empty_ids_returns_empty_list() -> None:
    response = client.get("/api/cards/detail", params={"ids": ""})
    assert response.status_code == 200
    assert response.json() == []


def test_bulk_card_detail_unknown_id_silently_omitted() -> None:
    # A bulk fetch has "give me what you have" semantics, not the single-card
    # endpoint's 404 — one bad id shouldn't fail the whole batch.
    response = client.get("/api/cards/detail", params={"ids": "amex-platinum,nonexistent"})
    assert response.status_code == 200
    ids = [c["id"] for c in response.json()]
    assert ids == ["amex-platinum"]


def test_bulk_card_detail_preserves_secured_variant_pairing_even_without_primary_in_batch() -> None:
    # Regression guard: the reverse secured/unsecured lookup must be resolved
    # against the whole catalog, not just the requested batch — otherwise
    # requesting only the secured card (without its unsecured primary also in
    # the batch) would wrongly lose its is_secured_variant_of pairing.
    response = client.get("/api/cards/detail", params={"ids": "us-bank-cash-plus-secured"})
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["is_secured_variant_of"] == "us-bank-cash-plus"


def test_amex_platinum_official_url() -> None:
    response = client.get("/api/cards/amex-platinum")
    assert response.status_code == 200
    data = response.json()
    assert data["official_url"] == (
        "https://www.americanexpress.com/us/credit-cards/card/platinum/"
        "?inav=en_us_menu_cards_personal_cards_platinum_card"
    )


@pytest.mark.parametrize("card_id", CARD_IDS)
def test_official_url_is_string_or_none(card_id: str) -> None:
    response = client.get(f"/api/cards/{card_id}")
    assert response.json()["official_url"] is None or isinstance(
        response.json()["official_url"], str
    )


@pytest.mark.parametrize("card_id", CARD_IDS)
def test_is_affiliate_link_false_for_every_card_today(card_id: str) -> None:
    """No card in the catalog has an affiliate relationship yet — the field
    exists so the disclosure UI is ready to go the moment one is added, not
    because anything is live now. Regression guard against a card ever
    getting silently flagged true without a deliberate, reviewed change.
    Checked on both the summary and full-detail payload, since the summary
    is what the ranking-integrity test in
    frontend/tests/utils/topPickCategories.test.ts actually depends on."""
    detail = client.get(f"/api/cards/{card_id}").json()
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == card_id)
    assert detail["is_affiliate_link"] is False
    assert summary["is_affiliate_link"] is False


def test_summary_is_affiliate_link_matches_full_detail() -> None:
    """CardSummary.is_affiliate_link mirrors Card.is_affiliate_link exactly
    — the Top Pick ranking path (which only ever sees CardSummary) reads
    the same value a detail page would, not a separately-tracked copy that
    could drift out of sync."""
    card_id = "amex-platinum"
    detail = client.get(f"/api/cards/{card_id}").json()
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == card_id)
    assert summary["is_affiliate_link"] == detail["is_affiliate_link"]


def test_annual_fees_are_correct() -> None:
    response = client.get("/api/cards")
    fees = {c["id"]: c["annual_fee"] for c in response.json()}
    assert fees["amex-platinum"] == 895
    assert fees["chase-sapphire-reserve"] == 795
    assert fees["capital-one-venture-x"] == 395
    assert fees["amex-delta-skymiles-platinum"] == 350
    assert fees["amex-gold"] == 325
    assert fees["amex-green"] == 150
    assert fees["amex-blue-cash-everyday"] == 0
    assert fees["amex-blue-cash-preferred"] == 95
    assert fees["amex-marriott-bonvoy-brilliant"] == 650
    assert fees["amex-marriott-bonvoy-bevy"] == 250
    assert fees["amex-hilton-honors"] == 0
    assert fees["amex-hilton-honors-surpass"] == 150
    assert fees["amex-hilton-honors-aspire"] == 550
    assert fees["amex-delta-skymiles-gold"] == 150
    assert fees["amex-delta-skymiles-reserve"] == 650
    assert fees["amex-delta-skymiles-blue"] == 0
    assert fees["chase-sapphire-preferred"] == 95
    assert fees["chase-freedom-unlimited"] == 0
    assert fees["chase-freedom-flex"] == 0
    assert fees["chase-freedom-rise"] == 0
    assert fees["chase-slate-edge"] == 0
    assert fees["chase-united-explorer"] == 150
    assert fees["chase-united-quest"] == 350
    assert fees["chase-united-club-infinite"] == 695
    assert fees["chase-southwest-rapid-rewards-plus"] == 99
    assert fees["chase-southwest-rapid-rewards-premier"] == 149
    assert fees["chase-southwest-rapid-rewards-priority"] == 229
    assert fees["chase-world-of-hyatt"] == 95
    assert fees["chase-marriott-bonvoy-boundless"] == 95
    assert fees["chase-marriott-bonvoy-bold"] == 0
    assert fees["chase-ihg-one-rewards-premier"] == 150
    assert fees["chase-ihg-one-rewards-traveler"] == 0
    assert fees["chase-disney-premier"] == 49
    assert fees["chase-amazon-prime-visa"] == 0
    assert fees["capital-one-venture"] == 95
    assert fees["capital-one-venture-one"] == 0
    assert fees["capital-one-savor"] == 0
    assert fees["capital-one-savor-one"] == 39
    assert fees["capital-one-quicksilver"] == 0
    assert fees["capital-one-quicksilver-one"] == 39
    assert fees["capital-one-platinum"] == 0
    assert fees["capital-one-key-rewards"] == 0
    assert fees["capital-one-rei-co-op"] == 0
    assert fees["capital-one-bjs-one"] == 0
    assert fees["capital-one-bjs-one-plus"] == 0
    assert fees["capital-one-kohls-rewards"] == 0
    assert fees["capital-one-tmobile"] == 0
    assert fees["capital-one-bass-pro-cabelas-club"] == 0
    assert fees["capital-one-quicksilver-secured"] == 0
    assert fees["capital-one-platinum-secured"] == 0
    assert fees["citi-strata"] == 0
    assert fees["citi-strata-premier"] == 95
    assert fees["citi-strata-elite"] == 595
    assert fees["citi-double-cash"] == 0
    assert fees["citi-diamond-preferred"] == 0
    assert fees["citi-simplicity"] == 0
    assert fees["citi-secured"] == 0
    assert fees["citi-aadvantage-platinum-select"] == 99
    assert fees["citi-aadvantage-executive"] == 695
    assert fees["citi-aadvantage-mileup"] == 0
    assert fees["citi-aadvantage-globe"] == 350
    assert fees["citi-costco-anywhere-visa"] == 0
    assert fees["citi-best-buy-visa"] == 0
    assert fees["citi-home-depot-consumer"] == 0
    assert fees["citi-att-points-plus"] == 0
    assert fees["citi-exxonmobil-smart-card-plus"] == 0
    assert fees["citi-macys"] == 0
    assert fees["citi-bloomingdales"] == 0
    assert fees["citi-dillards"] == 0
    assert fees["citi-wayfair"] == 0
    assert fees["citi-goodyear"] == 0
    assert fees["citi-llbean"] == 0
    assert fees["citi-tractor-supply"] == 0


def test_easy_credits_not_negative() -> None:
    response = client.get("/api/cards")
    for card in response.json():
        assert card["total_easy_credits"] >= 0
        assert card["total_max_credits"] >= card["total_easy_credits"]


def test_removed_credits_excluded_from_totals() -> None:
    """Credits marked removed=true must not contribute to easy/max credit totals."""
    response = client.get("/api/cards/amex-platinum")
    card = response.json()
    # Saks is removed (max_annual=0, removed=true) — verify it's in data but excluded from totals
    saks = next(c for c in card["credits"] if c["id"] == "saks")
    assert saks["removed"] is True
    # Recalculate totals manually and compare to summary
    summary_response = client.get("/api/cards")
    amex_summary = next(c for c in summary_response.json() if c["id"] == "amex-platinum")
    manual_easy = sum(
        c["default_value"] for c in card["credits"] if c["tier"] == "easy" and not c["removed"]
    )
    manual_max = sum(c["max_annual"] for c in card["credits"] if not c["removed"])
    assert amex_summary["total_easy_credits"] == manual_easy
    assert amex_summary["total_max_credits"] == manual_max


def test_credit_default_does_not_exceed_max() -> None:
    """Every credit's default_value must be <= max_annual."""
    for card_id in CARD_IDS:
        response = client.get(f"/api/cards/{card_id}")
        for credit in response.json()["credits"]:
            assert credit["default_value"] <= credit["max_annual"], (
                f"{card_id}/{credit['id']}: "
                f"default {credit['default_value']} > max {credit['max_annual']}"
            )


def test_earn_rate_multiplier_preserves_original_unit() -> None:
    """Percentage-based cash-back cards must render as "5%", not "5×" — the
    API used to reconstruct the multiplier string from a parsed float with a
    hardcoded × suffix, silently corrupting every %-based card's earn rate."""
    response = client.get("/api/cards/chase-freedom-flex")
    multipliers = [r["multiplier"] for r in response.json()["earn_rates"]]
    assert all("%" in m for m in multipliers), multipliers


def test_earn_rate_multiplier_preserves_ceiling_framing() -> None:
    """ "Up to N×"-style ceiling framing (and any trailing annotation like a
    footnote asterisk) must survive verbatim, not collapse to a bare "N×"."""
    response = client.get("/api/cards/bilt-blue")
    rates = {r["category"]: r["multiplier"] for r in response.json()["earn_rates"]}
    assert rates["Rent or mortgage (Bilt Housing Rewards)"] == "Up to 1.25×*"
    assert rates["Bilt partner restaurants (20,000+ U.S. locations)"] == "Up to 4×"


def test_verdict_text_fits_two_lines() -> None:
    """The verdict badge on the card detail page is a fixed 280px-wide box —
    text much beyond ~80 characters wraps past 2 lines and gets clipped
    against the card art next to it. This is a length proxy, not a pixel
    measurement (jsdom can't lay out real text), calibrated against the
    longest verdict that's confirmed to render at exactly 2 lines."""
    response = client.get("/api/cards")
    long_verdicts = [
        (c["id"], c["verdict"]["text"]) for c in response.json() if len(c["verdict"]["text"]) > 80
    ]
    assert long_verdicts == []


def test_healthz_endpoint() -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_healthz_stays_up_when_the_database_is_unreachable(monkeypatch) -> None:
    """The whole reason /healthz exists separately from /health. Render's
    healthCheckPath points here, and Render restarts a service whose health
    check keeps failing — so if this endpoint ever grew a database dependency,
    a Neon outage would start restarting a web process that was serving fine.

    Uses the same broken-engine swap as the /health test below, and asserts
    the opposite outcome: /health must notice the outage, /healthz must not
    care. Both assertions matter, and they must not drift into agreement."""
    import backend.main as main_module

    class _BrokenEngine:
        def connect(self):
            raise Exception("simulated DB outage")

    monkeypatch.setattr(main_module, "engine", _BrokenEngine())

    assert client.get("/healthz").status_code == 200
    assert client.get("/health").status_code == 503


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_endpoint_reports_503_when_the_database_is_unreachable(monkeypatch) -> None:
    """Regression test: the old version of this endpoint never touched the
    database at all, so it would report "ok" even with a fully dead
    connection pool (e.g. Neon's free-tier compute auto-suspending). Swap
    out backend.main's `engine` for one whose connect() always raises,
    without touching the real shared engine every other test relies on."""
    import backend.main as main_module

    class _BrokenEngine:
        def connect(self):
            raise Exception("simulated DB outage")

    monkeypatch.setattr(main_module, "engine", _BrokenEngine())

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["detail"] == "database unreachable"


# ─── intro APR / balance transfer / foreign transaction fee ───────────────────
# Sourced from real issuer terms per-card (see backend/models.py
# Card.intro_apr_purchases), rolled out incrementally by issuer. None means
# "not yet audited" for that card, not "confirmed absent" — distinct states.


@pytest.mark.parametrize("card_id", CARD_IDS)
def test_summary_apr_and_fx_fields_match_full_detail(card_id: str) -> None:
    """CardSummary's three fields mirror Card's exactly, whatever their
    current value — the Compare tab's Category chips (which only ever see
    CardSummary) must never read a value that could drift from the detail
    page's own. Same pattern as the is_affiliate_link parity test."""
    detail = client.get(f"/api/cards/{card_id}").json()
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == card_id)
    for field in ("intro_apr_purchases", "intro_apr_balance_transfers", "foreign_transaction_fee"):
        assert summary[field] == detail[field], field


def test_has_lounge_access_true_for_a_known_lounge_card() -> None:
    """amex-platinum has lounge_access "included", confirming has_lounge_access
    is actually derived from that field, not hardcoded false."""
    detail = client.get("/api/cards/amex-platinum").json()
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == "amex-platinum")
    assert detail["has_lounge_access"] is True
    assert summary["has_lounge_access"] is True


def test_store_only_rewards_and_closed_cards_reach_detail_and_summary() -> None:
    summaries = {c["id"]: c for c in client.get("/api/cards").json()}
    assert summaries["citi-wayfair"]["rewards_redeemable"] == "store_only"
    assert summaries["amex-green"]["open_to_new_applicants"] is False
    assert summaries["amex-gold"]["rewards_redeemable"] == "anywhere"
    assert summaries["amex-gold"]["open_to_new_applicants"] is True
    assert client.get("/api/cards/citi-wayfair").json()["points"]["redeemable"] == "store_only"
    assert client.get("/api/cards/amex-green").json()["open_to_new_applicants"] is False


def test_has_lounge_access_false_for_a_card_with_no_such_perk() -> None:
    detail = client.get("/api/cards/chase-freedom-unlimited").json()
    assert detail["has_lounge_access"] is False


@pytest.mark.parametrize(
    ("level", "expected"),
    [("included", True), ("passes", True), ("paid", False), ("none", False), (None, False)],
)
def test_only_free_entry_counts_as_lounge_access(level, expected) -> None:
    assert _has_lounge_access(level) is expected


def test_intro_apr_shape_when_present() -> None:
    """Whichever card ends up with an audited intro-APR offer, the field is
    a {rate, months} object, not a bare number or string."""
    cards = client.get("/api/cards").json()
    audited = [c for c in cards if c["intro_apr_purchases"] is not None]
    if not audited:
        pytest.skip("no card has an audited intro_apr_purchases offer yet")
    sample = audited[0]["intro_apr_purchases"]
    assert set(sample.keys()) == {"rate", "months"}
    assert isinstance(sample["rate"], str)
    assert isinstance(sample["months"], int)


# Chase pilot batch (2026-08-01/02): all 19 Chase cards researched against
# Chase's own official pages. Only the three cards Chase actually markets on
# 0% APR carry the offer — every premium/travel/co-brand Chase card was
# confirmed (not just left unaudited) to have none. See
# [[project_apr_balance_transfer_fx_fee_audit]] memory for the full source
# list and the remaining-issuers backlog.
@pytest.mark.parametrize(
    "card_id,purchases_months,bt_months,fx_fee",
    [
        ("chase-freedom-unlimited", 15, 15, True),
        ("chase-freedom-flex", 15, 15, False),
    ],
)
def test_chase_cards_with_a_real_intro_apr_offer(
    card_id: str, purchases_months: int, bt_months: int, fx_fee: bool
) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["intro_apr_purchases"] == {"rate": "0%", "months": purchases_months}
    assert detail["intro_apr_balance_transfers"] == {"rate": "0%", "months": bt_months}
    assert detail["foreign_transaction_fee"] is fx_fee


@pytest.mark.parametrize(
    "card_id",
    [
        "chase-sapphire-preferred",
        "chase-sapphire-reserve",
        "chase-united-explorer",
        "chase-united-quest",
        "chase-united-club-infinite",
        "chase-world-of-hyatt",
        "chase-marriott-bonvoy-boundless",
        "chase-marriott-bonvoy-bold",
        "chase-ihg-one-rewards-premier",
        "chase-ihg-one-rewards-traveler",
        "chase-southwest-rapid-rewards-plus",
        "chase-southwest-rapid-rewards-premier",
        "chase-southwest-rapid-rewards-priority",
    ],
)
def test_chase_travel_and_cobrand_cards_confirmed_no_foreign_transaction_fee(card_id: str) -> None:
    """These were actively researched and confirmed fee-free, not just left
    unaudited — distinct from a card this pilot batch didn't cover yet."""
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["foreign_transaction_fee"] is False
    assert detail["intro_apr_purchases"] is None
    assert detail["intro_apr_balance_transfers"] is None


def test_chase_cards_with_confirmed_foreign_transaction_fee() -> None:
    # Freedom Flex/Unlimited/Rise/Slate Edge/Disney Premier all confirmed to
    # currently charge 3% (Freedom Flex is scheduled to drop it 2026-09-20,
    # still in the future as of this audit).
    for card_id in (
        "chase-freedom-rise",
        "chase-disney-premier",
        "chase-amazon-prime-visa",
        "chase-slate-edge",
    ):
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["intro_apr_purchases"] is None
        assert detail["intro_apr_balance_transfers"] is None
    assert client.get("/api/cards/chase-freedom-rise").json()["foreign_transaction_fee"] is True
    assert client.get("/api/cards/chase-disney-premier").json()["foreign_transaction_fee"] is True
    assert client.get("/api/cards/chase-slate-edge").json()["foreign_transaction_fee"] is True
    assert (
        client.get("/api/cards/chase-amazon-prime-visa").json()["foreign_transaction_fee"] is False
    )


# Round 2 of the Chase pilot (2026-08-02): variable_apr/balance_transfer_apr/
# balance_transfer_fee/foreign_transaction_fee_rate, sourced from Chase's own
# Pricing & Terms pages/PDFs. Detail-only (not on CardSummary) — see
# [[project_apr_balance_transfer_fx_fee_audit]].
def test_variable_apr_and_fee_fields_are_detail_only_not_on_summary() -> None:
    summary = next(
        c for c in client.get("/api/cards").json() if c["id"] == "chase-sapphire-reserve"
    )
    for field in (
        "variable_apr",
        "balance_transfer_apr",
        "balance_transfer_fee",
        "foreign_transaction_fee_rate",
    ):
        assert field not in summary


@pytest.mark.parametrize(
    "card_id,variable_apr,balance_transfer_apr",
    [
        # Confirmed identical purchase/BT ranges.
        ("chase-freedom-unlimited", "18.74%-28.24%", "18.74%-28.24%"),
        # Re-checked 2026-12-31 against a pricing table dated 12/15/2026 (Prime 7.25%).
        ("chase-freedom-flex", "18.74%-28.24%", "18.74%-28.24%"),
        ("chase-amazon-prime-visa", "19.24%-27.99%", "19.24%-27.99%"),
        # Re-verified 2026-08-03 against Chase's current Pricing & Terms pages:
        # every one of these previously had a genuinely distinct BT APR range
        # (the whole reason this field isn't just derived from variable_apr) —
        # Prime Rate has since moved and Chase re-grouped Purchase/
        # My Chase Loan/Balance Transfer APR under one range for all of them.
        # Kept as their own group since a future audit could easily find this
        # has reverted, unlike the cards above which were never distinct.
        ("chase-sapphire-reserve", "19.99%-28.49%", "19.99%-28.49%"),
        # Re-checked 2026-12-31 against a pricing table dated 12/15/2026 (Prime 7.25%).
        ("chase-ihg-one-rewards-premier", "19.74%-28.24%", "19.74%-28.24%"),
        ("chase-marriott-bonvoy-boundless", "19.74%-28.24%", "19.74%-28.24%"),
        ("chase-united-club-infinite", "20.24%-28.74%", "20.24%-28.74%"),
    ],
)
def test_chase_variable_and_balance_transfer_apr(
    card_id: str, variable_apr: str, balance_transfer_apr: str
) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["variable_apr"] == variable_apr
    assert detail["balance_transfer_apr"] == balance_transfer_apr


def test_chase_balance_transfer_fee_standard_vs_prime_visa_exception() -> None:
    standard = "Either $5 or 5% of the amount of each transfer, whichever is greater"
    assert (
        client.get("/api/cards/chase-sapphire-reserve").json()["balance_transfer_fee"] == standard
    )
    assert (
        client.get("/api/cards/chase-amazon-prime-visa").json()["balance_transfer_fee"]
        == "Either $5 or 4% of the amount of each transfer, whichever is greater"
    )


def test_chase_foreign_transaction_fee_rate_matches_the_boolean() -> None:
    # Cards confirmed to charge 3% match `foreign_transaction_fee: true`;
    # cards confirmed fee-free have a null rate, not "0%" — there's nothing
    # to quote from a Pricing & Terms table that doesn't list the fee.
    for card_id in ("chase-freedom-unlimited", "chase-disney-premier"):
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["foreign_transaction_fee"] is True
        assert detail["foreign_transaction_fee_rate"] == "3%"
    for card_id in ("chase-sapphire-reserve", "chase-amazon-prime-visa", "chase-freedom-flex"):
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["foreign_transaction_fee"] is False
        assert detail["foreign_transaction_fee_rate"] is None


# Amex batch (2026-08-02): all 14 Amex cards researched against Amex's own
# official Terms/Cardmember Agreement pages. Charge cards (Platinum, Gold,
# Green) don't support balance transfers at all — confirmed via their own
# terms disclosures, not assumed from the product type — so those three
# fields resolve to null rather than being forced into a shape that doesn't
# apply. See [[project_apr_balance_transfer_fx_fee_audit]].
@pytest.mark.parametrize(
    "card_id",
    [
        "amex-platinum",
        "amex-gold",
        "amex-green",
        "amex-delta-skymiles-gold",
        "amex-delta-skymiles-platinum",
        "amex-delta-skymiles-reserve",
        "amex-hilton-honors",
        "amex-hilton-honors-aspire",
        "amex-marriott-bonvoy-bevy",
        "amex-marriott-bonvoy-brilliant",
    ],
)
def test_amex_cards_confirmed_no_balance_transfer_support(card_id: str) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["intro_apr_balance_transfers"] is None
    assert detail["balance_transfer_apr"] is None
    assert detail["balance_transfer_fee"] is None
    assert detail["foreign_transaction_fee"] is False


@pytest.mark.parametrize(
    "card_id,intro_months",
    [
        ("amex-blue-cash-everyday", 15),
        ("amex-blue-cash-preferred", 12),
    ],
)
def test_amex_blue_cash_cards_carry_the_only_fx_fee_in_the_amex_lineup(
    card_id: str, intro_months: int
) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["intro_apr_purchases"] == {"rate": "0%", "months": intro_months}
    assert detail["intro_apr_balance_transfers"] == {"rate": "0%", "months": intro_months}
    assert detail["foreign_transaction_fee"] is True
    assert detail["foreign_transaction_fee_rate"] == "2.7%"
    assert (
        detail["balance_transfer_fee"]
        == "Either $5 or 3% of the amount of each transfer, whichever is greater"
    )


def test_amex_hilton_surpass_no_longer_has_an_intro_offer_or_bt_support() -> None:
    # Re-verified 2026-08-03: round 2 found this card as "the only Amex card
    # with a two-tier BT fee" (0% intro APR + a 3%-then-5% BT fee) — its
    # current rates-and-fees page has neither an introductory APR mention
    # nor a "Balance Transfer" section at all, a real product change.
    detail = client.get("/api/cards/amex-hilton-honors-surpass").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["intro_apr_balance_transfers"] is None
    assert detail["balance_transfer_apr"] is None
    assert detail["balance_transfer_fee"] is None


def test_amex_delta_blue_no_intro_offer_and_no_longer_supports_balance_transfers() -> None:
    # Re-verified 2026-08-03 against Amex's current rates-and-fees page for
    # this exact card: no "Balance Transfer" section appears anywhere on it
    # (unlike round 2, which found it supported BT at a standard rate with
    # no 0% promo) — a real product change, not a stale re-read.
    detail = client.get("/api/cards/amex-delta-skymiles-blue").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["intro_apr_balance_transfers"] is None
    assert detail["balance_transfer_apr"] is None
    assert detail["balance_transfer_fee"] is None


def test_amex_variable_apr_and_fee_fields_are_detail_only_not_on_summary() -> None:
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == "amex-platinum")
    for field in (
        "variable_apr",
        "balance_transfer_apr",
        "balance_transfer_fee",
        "foreign_transaction_fee_rate",
    ):
        assert field not in summary


# Capital One batch (2026-08-02): all 17 cards researched. Capital One's
# balance-transfer fee follows a consistent issuer-wide pattern across
# nearly every card — $0 if transferred at the card's own standard APR,
# 3-4% only if transferred at a promotional (often 0%) rate Capital One
# separately offers — quoted verbatim rather than force-fit into a single
# number. See [[project_apr_balance_transfer_fx_fee_audit]].
def test_capital_one_no_card_charges_a_foreign_transaction_fee() -> None:
    # Distinct from Chase/Amex: Capital One's own stated policy is that none
    # of its US-issued cards charge one, confirmed per-card during research.
    ids = [
        "capital-one-venture-x",
        "capital-one-venture",
        "capital-one-venture-one",
        "capital-one-savor",
        "capital-one-savor-one",
        "capital-one-quicksilver",
        "capital-one-quicksilver-one",
        "capital-one-quicksilver-secured",
        "capital-one-platinum",
        "capital-one-platinum-secured",
        "capital-one-key-rewards",
        "capital-one-bjs-one",
        "capital-one-bjs-one-plus",
        "capital-one-kohls-rewards",
        "capital-one-bass-pro-cabelas-club",
        "capital-one-rei-co-op",
        "capital-one-tmobile",
    ]
    for card_id in ids:
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["foreign_transaction_fee"] is False
        assert detail["foreign_transaction_fee_rate"] is None


@pytest.mark.parametrize(
    "card_id,intro_months",
    [
        ("capital-one-venture-one", 15),
        ("capital-one-savor", 12),
        ("capital-one-quicksilver", 15),
    ],
)
def test_capital_one_cards_with_a_real_intro_apr_offer(card_id: str, intro_months: int) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["intro_apr_purchases"] == {"rate": "0%", "months": intro_months}
    assert detail["intro_apr_balance_transfers"] == {"rate": "0%", "months": intro_months}
    assert "3%" in detail["balance_transfer_fee"] or "4%" in detail["balance_transfer_fee"]


def test_capital_one_premium_travel_cards_have_no_intro_offer() -> None:
    for card_id in ("capital-one-venture-x", "capital-one-venture"):
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["intro_apr_purchases"] is None
        assert detail["intro_apr_balance_transfers"] is None
        # Capital One's application terms print three tiers; the product page shows only the range.
        assert detail["variable_apr"] == "19.99%, 24.99% or 28.99%, based on creditworthiness"


def test_capital_one_kohls_no_longer_has_an_intro_offer() -> None:
    # Re-verified 2026-08-03: round 1 found a 12-month 0% intro APR with a
    # 19.49%-28.49% ongoing range; the current disclosure shows a flat rate
    # with no intro period. Re-checked 2026-11-13 against the live Kohl's
    # application terms: Prime plus 22.74%, so 29.74% at a 7.00% Prime Rate.
    detail = client.get("/api/cards/capital-one-kohls-rewards").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["intro_apr_balance_transfers"] is None
    assert detail["variable_apr"] == "29.74%"


def test_capital_one_savor_one_no_longer_has_an_intro_offer() -> None:
    # Re-verified 2026-08-03 directly against capitalone.com/credit-cards/
    # savorone/ (this card's own stored official_url): round 1 found a
    # 12-month 0% intro APR on purchases and balance transfers with an
    # 18.49%-28.49% ongoing range; the current page shows neither — a flat
    # rate with no intro period at all, a real product change (this
    # card is now positioned for Fair credit, unlike the Excellent-credit
    # Savor sibling, which still has its intro offer).
    detail = client.get("/api/cards/capital-one-savor-one").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["intro_apr_balance_transfers"] is None


def test_capital_one_bass_pro_cabelas_has_a_bifurcated_purchase_apr() -> None:
    # A genuinely two-tier rate (special in-store rate vs. everything else)
    # rather than a single range — stored verbatim, not force-averaged.
    # Re-checked 2026-11-13: the Q3 2026 agreement prints the "everything
    # else" tier as a range, so it is stored as one.
    detail = client.get("/api/cards/capital-one-bass-pro-cabelas-club").json()
    assert "9.99%" in detail["variable_apr"]
    assert detail["balance_transfer_apr"] == "19.74% - 30.74%, based on creditworthiness"


def test_capital_one_bjs_cards_share_the_same_tiered_apr() -> None:
    # Re-verified 2026-08-03: now a 2-tier rate, not 3 — same finding
    # (both cards share identical APR terms), different current numbers.
    tiered = "19.99% or 28.74%, based on creditworthiness"
    for card_id in ("capital-one-bjs-one", "capital-one-bjs-one-plus"):
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["variable_apr"] == tiered
        assert detail["intro_apr_purchases"] is None


def test_capital_one_variable_apr_and_fee_fields_are_detail_only_not_on_summary() -> None:
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == "capital-one-venture-x")
    for field in (
        "variable_apr",
        "balance_transfer_apr",
        "balance_transfer_fee",
        "foreign_transaction_fee_rate",
    ):
        assert field not in summary


# Citi batch (2026-08-02): all 23 cards researched. Citi is the first issuer
# where the purchase and balance-transfer intro periods genuinely differ in
# length on the same card (not just presence/absence like Chase's AAdvantage
# MileUp-style asymmetry): Diamond Preferred (12mo purchases / 21mo BT).
# Simplicity was 18/21 until Citi moved its BT intro to 18 months; its own
# pricing table read 2026-11-13 shows 18/18, pinned here so it can't drift back.
# See [[project_apr_balance_transfer_fx_fee_audit]].
@pytest.mark.parametrize(
    "card_id,purchases_months,bt_months",
    [
        ("citi-simplicity", 18, 18),
        ("citi-diamond-preferred", 12, 21),
    ],
)
def test_citi_intro_apr_durations_per_period(
    card_id: str, purchases_months: int, bt_months: int
) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["intro_apr_purchases"] == {"rate": "0%", "months": purchases_months}
    assert detail["intro_apr_balance_transfers"] == {"rate": "0%", "months": bt_months}


def test_citi_aadvantage_mileup_has_no_intro_offer() -> None:
    # Neither Citi's fact sheet nor AA's terms show one, read Nov 7, 2026.
    detail = client.get("/api/cards/citi-aadvantage-mileup").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["intro_apr_balance_transfers"] is None


def test_citi_goodyear_left_genuinely_unconfirmed_foreign_transaction_fee() -> None:
    # Goodyear's pricing table has no foreign transaction row, and the card is
    # closed-loop, so null here means "not yet audited", not "confirmed
    # fee-free". Dillard's Mastercard was settled on 2026-11-13: its pricing
    # table charges 3%.
    detail = client.get("/api/cards/citi-goodyear").json()
    assert detail["foreign_transaction_fee"] is None
    assert detail["foreign_transaction_fee_rate"] is None


def test_citi_store_financing_cards_have_no_blanket_intro_offer() -> None:
    # Home Depot and ExxonMobil offer deferred-interest financing scoped to
    # specific purchase amounts, not a blanket account-wide intro APR — same
    # non-fit as Amazon Prime Visa in the Chase batch, left null rather than
    # force-fit into {rate, months}. Neither pricing table has a balance
    # transfer row (read 2026-11-13), so the APR says so rather than null.
    for card_id in ("citi-home-depot-consumer", "citi-exxonmobil-smart-card-plus"):
        detail = client.get(f"/api/cards/{card_id}").json()
        assert detail["intro_apr_purchases"] is None
        assert detail["balance_transfer_apr"] == "Not offered"
        assert detail["balance_transfer_fee"] == "Not offered"


def test_citi_variable_apr_and_fee_fields_are_detail_only_not_on_summary() -> None:
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == "citi-strata-premier")
    for field in (
        "variable_apr",
        "balance_transfer_apr",
        "balance_transfer_fee",
        "foreign_transaction_fee_rate",
    ):
        assert field not in summary


# US Bank batch (2026-08-02): all 9 cards researched. US Bank uses a single
# consistent balance-transfer fee across its whole lineup ("5% of each
# transfer amount, $5 minimum"), unlike Citi/Capital One's tiered structures.
# See [[project_apr_balance_transfer_fx_fee_audit]].
def test_us_bank_split_has_no_revolving_apr_by_design() -> None:
    # Every purchase auto-splits into an interest-free installment plan —
    # there's no revolving balance/APR concept to audit, unlike a card that's
    # simply "not yet audited". Confirmed and described, not left blank.
    detail = client.get("/api/cards/us-bank-split").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["balance_transfer_apr"] is None
    assert detail["balance_transfer_fee"] is None
    assert "split into" in detail["variable_apr"]
    assert detail["foreign_transaction_fee"] is True
    assert detail["foreign_transaction_fee_rate"] == "3%"


@pytest.mark.parametrize(
    "card_id,intro_months",
    [
        ("us-bank-altitude-connect", 15),
        ("us-bank-altitude-go", 15),
        ("us-bank-cash-plus", 15),
        ("us-bank-shield", 21),
        ("us-bank-smartly", 12),
    ],
)
def test_us_bank_cards_with_a_real_intro_apr_offer(card_id: str, intro_months: int) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["intro_apr_purchases"] == {"rate": "0%", "months": intro_months}
    assert detail["intro_apr_balance_transfers"] == {"rate": "0%", "months": intro_months}
    assert detail["balance_transfer_fee"] == "5% of each transfer amount, $5 minimum"


def test_us_bank_altitude_connect_is_the_only_fee_free_us_bank_card() -> None:
    # Every other US Bank card charges 3%; Altitude Connect is the one
    # exception, confirmed rather than assumed from the "Altitude" naming.
    detail = client.get("/api/cards/us-bank-altitude-connect").json()
    assert detail["foreign_transaction_fee"] is False
    assert detail["foreign_transaction_fee_rate"] is None


def test_us_bank_variable_apr_and_fee_fields_are_detail_only_not_on_summary() -> None:
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == "us-bank-shield")
    for field in (
        "variable_apr",
        "balance_transfer_apr",
        "balance_transfer_fee",
        "foreign_transaction_fee_rate",
    ):
        assert field not in summary


# BofA batch (2026-08-02): all 10 cards researched. BofA's balance-transfer
# fee uses the same intro/standard two-tier shape as Chase's Freedom Flex/
# Unlimited (3% within the first 60 days, 5% after). The Sep 2026 refresh found
# this is NOT uniform across the lineup: BankAmericard has no 3% intro tier, and
# BofA's index page states a flat 5% for it. So the intro-APR offer and the
# two-tier transfer fee are separate facts and are asserted separately. See
# [[project_apr_balance_transfer_fx_fee_audit]].
@pytest.mark.parametrize(
    "card_id,intro_months",
    [
        ("bofa-unlimited-cash-rewards", 15),
        ("bofa-customized-cash-rewards", 15),
        ("bofa-travel-rewards", 15),
        ("bofa-bankamericard", 21),
    ],
)
def test_bofa_cards_with_a_real_intro_apr_offer(card_id: str, intro_months: int) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["intro_apr_purchases"] == {"rate": "0%", "months": intro_months}
    assert detail["intro_apr_balance_transfers"] == {"rate": "0%", "months": intro_months}


@pytest.mark.parametrize(
    "card_id",
    [
        "bofa-unlimited-cash-rewards",
        "bofa-customized-cash-rewards",
        "bofa-travel-rewards",
    ],
)
def test_bofa_cards_with_a_two_tier_intro_balance_transfer_fee(card_id: str) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["balance_transfer_fee"] == "3% for the first 60 days of account opening; 5% after"


def test_bofa_bankamericard_has_a_flat_transfer_fee_despite_its_intro_apr() -> None:
    # The exception to the rule above, and an easy one to get wrong: the card has
    # the lineup's longest intro APR (21 cycles) and no intro transfer fee at all.
    detail = client.get("/api/cards/bofa-bankamericard").json()
    assert detail["balance_transfer_fee"] == "5% of the amount of each transaction"


def test_bofa_travel_rewards_has_no_foreign_transaction_fee_unlike_cash_cards() -> None:
    # Distinct from Unlimited/Customized Cash Rewards, which both charge 3%.
    detail = client.get("/api/cards/bofa-travel-rewards").json()
    assert detail["foreign_transaction_fee"] is False
    assert detail["foreign_transaction_fee_rate"] is None
    for card_id in ("bofa-unlimited-cash-rewards", "bofa-customized-cash-rewards"):
        cash_detail = client.get(f"/api/cards/{card_id}").json()
        assert cash_detail["foreign_transaction_fee"] is True
        assert cash_detail["foreign_transaction_fee_rate"] == "3%"


def test_bofa_premium_rewards_cards_have_no_intro_offer_and_flat_bt_fees() -> None:
    # Premium/Elite skip the intro-APR structure entirely and quote their transfer
    # fee off the terms' fee table rather than off an intro offer. Both are a flat
    # 5%, read from each card's offer terms on Nov 7, 2026.
    detail = client.get("/api/cards/bofa-premium-rewards").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["balance_transfer_fee"] == "5% of the amount of each transaction"
    elite_detail = client.get("/api/cards/bofa-premium-rewards-elite").json()
    assert elite_detail["intro_apr_purchases"] is None
    assert elite_detail["balance_transfer_fee"] == "5% of the amount of each transaction"


def test_bofa_variable_apr_and_fee_fields_are_detail_only_not_on_summary() -> None:
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == "bofa-bankamericard")
    for field in (
        "variable_apr",
        "balance_transfer_apr",
        "balance_transfer_fee",
        "foreign_transaction_fee_rate",
    ):
        assert field not in summary


# Bilt batch (2026-08-02): all 3 Bilt 2.0 cards researched. Bilt launched with
# the catalog's only intro-APR promo that wasn't 0%: a real 10% teaser rate for
# 12 months, the edge case `IntroApr.rate` is kept as a string for (see
# frontend/src/types/cards.ts). By the 2026-12-31 re-check it was gone: Bilt's
# Rates & Fees PDF, titled "No Intro", has no intro APR row for any tier, and
# neither the card pages nor the Offer Terms mention one. Balance transfers were
# never eligible. See [[project_apr_balance_transfer_fx_fee_audit]].
@pytest.mark.parametrize("card_id", ["bilt-blue", "bilt-obsidian", "bilt-palladium"])
def test_bilt_cards_no_longer_list_an_intro_apr(card_id: str) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["intro_apr_balance_transfers"] is None
    assert detail["variable_apr"] == "26.99%-34.99%"
    assert detail["foreign_transaction_fee"] is False


@pytest.mark.parametrize("card_id", ["bilt-blue", "bilt-obsidian", "bilt-palladium"])
def test_bilt_cards_share_one_bt_fee(card_id: str) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["balance_transfer_fee"] == "The greater of 5% or $5"


def test_bilt_variable_apr_and_fee_fields_are_detail_only_not_on_summary() -> None:
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == "bilt-blue")
    for field in (
        "variable_apr",
        "balance_transfer_apr",
        "balance_transfer_fee",
        "foreign_transaction_fee_rate",
    ):
        assert field not in summary


# Wells Fargo batch (2026-08-02): all 8 cards researched — the final issuer,
# closing out backlog #11 across all 103 cards. Wells Fargo quotes ongoing
# APR as three discrete creditworthiness tiers (e.g. "18.49%, 24.49%, or
# 28.49%"), not a min-max range — stored verbatim like Citi's BJ's/REI tiers
# and Capital One's tiered cards, not force-converted to a range. See
# [[project_apr_balance_transfer_fx_fee_audit]].
def test_wells_fargo_autograph_has_no_balance_transfer_intro_offer() -> None:
    # Sep 2026 refresh: this card has a 12-month purchase intro APR and NO
    # balance-transfer intro APR at all (Wells Fargo's own terms carry no
    # promotional BT row). balance_transfer_apr matches the same tiered
    # purchase-APR string, not a separate range; an earlier version of this
    # test asserted a fabricated 18-month BT intro and a range that was
    # simply the purchase APR shifted down by one point at both ends.
    detail = client.get("/api/cards/wells-fargo-autograph").json()
    assert detail["intro_apr_purchases"] == {"rate": "0%", "months": 12}
    assert detail["intro_apr_balance_transfers"] is None
    assert detail["variable_apr"] == "18.99%, 24.99%, or 28.99% (based on creditworthiness)"
    assert detail["balance_transfer_apr"] == "18.99%, 24.99%, or 28.99% (based on creditworthiness)"


@pytest.mark.parametrize(
    "card_id,intro_months",
    [
        ("wells-fargo-active-cash", 12),
        ("wells-fargo-reflect", 21),
    ],
)
def test_wells_fargo_cards_with_symmetric_intro_apr_offer(card_id: str, intro_months: int) -> None:
    detail = client.get(f"/api/cards/{card_id}").json()
    assert detail["intro_apr_purchases"] == {"rate": "0%", "months": intro_months}
    assert detail["intro_apr_balance_transfers"] == {"rate": "0%", "months": intro_months}


def test_wells_fargo_autograph_journey_has_no_intro_offer_and_a_flat_bt_fee() -> None:
    detail = client.get("/api/cards/wells-fargo-autograph-journey").json()
    assert detail["intro_apr_purchases"] is None
    assert detail["intro_apr_balance_transfers"] is None
    # Sep 2026 refresh: Wells Fargo's own terms carry a 3%-for-120-days intro
    # tier on this card's transfer fee, the same shape as Active Cash. The
    # file previously stored only the go-to 5% and omitted the intro tier.
    assert detail["balance_transfer_fee"] == (
        "Introductory fee of $5 or 3% of each transfer, whichever is greater, "
        "for 120 days from account opening; up to $5 or 5% after"
    )


def test_wells_fargo_variable_apr_and_fee_fields_are_detail_only_not_on_summary() -> None:
    summary = next(c for c in client.get("/api/cards").json() if c["id"] == "wells-fargo-reflect")
    for field in (
        "variable_apr",
        "balance_transfer_apr",
        "balance_transfer_fee",
        "foreign_transaction_fee_rate",
    ):
        assert field not in summary


# ─── Round 3 (#12): cash advance/penalty APR, pay-over-time fee, penalty
# fees, and Welcome Bonus — same detail-only, verbatim-string, incremental
# per-issuer rollout as the round 1/2 fields above. None = not yet audited.


def test_round_3_apr_and_fee_fields_are_detail_only_not_on_summary() -> None:
    summary = next(
        c for c in client.get("/api/cards").json() if c["id"] == "chase-sapphire-reserve"
    )
    for field in (
        "cash_advance_apr",
        "penalty_apr",
        "penalty_apr_trigger",
        "pay_over_time_fee",
        "late_payment_fee",
        "returned_payment_fee",
        "returned_check_fee",
        "welcome_bonus",
    ):
        assert field not in summary


CARDS_DIR = Path(__file__).parent.parent.parent / "backend" / "data" / "cards"


def test_welcome_bonus_is_captured_but_never_served() -> None:
    """Offers can change daily or weekly, so the card files keep them for internal
    use and no API response may carry them."""
    raw = json.loads((CARDS_DIR / "amex" / "amex-gold.json").read_text())
    assert raw["welcome_bonus"]
    assert Card(**raw).welcome_bonus is not None
    assert "welcome_bonus" not in Card(**raw).model_dump()

    all_ids = [c["id"] for c in client.get("/api/cards").json()]
    for response in (
        client.get("/api/cards"),
        client.get("/api/cards/detail", params={"ids": ",".join(all_ids)}),
        client.get("/api/cards/amex-gold"),
    ):
        assert "welcome_bonus" not in response.text


def test_catalog_response_is_gzipped() -> None:
    """The catalog is ~115 KB of repetitive JSON fetched on the issuer and Top
    Pick pages, and compresses by roughly 8x. Without GZipMiddleware every
    visitor paid the full weight, so pin that it's actually applied."""
    response = client.get("/api/cards", headers={"Accept-Encoding": "gzip"})

    assert response.status_code == 200
    assert response.headers.get("content-encoding") == "gzip"


def test_small_responses_are_not_gzipped() -> None:
    """minimum_size exists so tiny responses don't pay a compression pass that
    costs more than the bytes it saves."""
    response = client.get("/health", headers={"Accept-Encoding": "gzip"})

    assert response.status_code == 200
    assert "content-encoding" not in response.headers


def test_card_detail_serves_the_day_each_card_was_last_checked():
    """From the same records, and by the same rule, as the MCP server's verified_on."""
    records = Path(__file__).parents[2] / "backend" / "data" / "refresh"
    ids = [card["id"] for card in client.get("/api/cards").json()]
    served = client.get("/api/cards/detail", params={"ids": ",".join(ids)}).json()
    assert len(served) == len(ids) == 109
    for card in served:
        record = json.loads((records / f"{card['id']}.json").read_text())
        assert card["last_checked_on"] == record["last_verified_ok_at"], card["id"]
    assert client.get("/api/cards/amex-green").json()["last_checked_on"] == "2026-11-08"


def test_a_card_edited_since_its_check_serves_no_date(monkeypatch):
    digests = catalog.read_facts_digests() | {"amex-gold": "edited"}
    monkeypatch.setattr(catalog, "read_facts_digests", lambda: digests)
    catalog.last_checked_dates.cache_clear()
    try:
        assert client.get("/api/cards/amex-gold").json()["last_checked_on"] is None
        assert client.get("/api/cards/amex-platinum").json()["last_checked_on"] == "2026-12-31"
    finally:
        catalog.last_checked_dates.cache_clear()
