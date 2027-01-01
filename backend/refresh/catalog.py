"""The card files' side of a check: their fact digests, and the date each card was last checked."""

import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from backend.refresh.state import facts_digest, load_all
from backend.scripts.seed_catalog import is_staged

CARDS_DIR = Path(__file__).resolve().parent.parent / "data" / "cards"


def read_facts_digests(cards_dir: Path = CARDS_DIR) -> dict[str, str]:
    digests = {}
    for path in cards_dir.glob("**/*.json"):
        # Relative, so a parent folder named staging cannot hide the whole catalog.
        if not is_staged(str(path.relative_to(cards_dir))):
            card = json.loads(path.read_text(encoding="utf-8"))
            digests[card["id"]] = facts_digest(card)
    return digests


@lru_cache(maxsize=1)
def last_checked_dates() -> dict[str, date | None]:
    """Read once per process: the files only change with a deploy. None when a card has no check,
    or when its facts were edited after the one it has."""
    digests = read_facts_digests()
    return {card_id: s.last_verified_ok_at for card_id, s in load_all(digests, digests).items()}
