"""Has the prime rate moved since the catalog's APRs were last checked?

Nearly every APR in the catalog is the prime rate plus a margin, so one Fed move leaves all of
them stale at once, whatever each card's own review date says. This compares the rate recorded in
backend/data/prime_rate.json with the Federal Reserve's daily series and prints what the weekly
workflow needs to open a reminder. Standard library only, so the workflow needs no install step.
"""

import csv
import io
import json
import sys
import urllib.request
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

RECORD = Path(__file__).resolve().parents[1] / "data" / "prime_rate.json"
SERIES_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DPRIME"
# The prime rate has stayed between 2% and 21.5% since 1947. Outside this, the download is wrong.
PLAUSIBLE = (Decimal("1"), Decimal("25"))


def observations(csv_text: str) -> list[tuple[date, Decimal]]:
    """Every dated rate in the series. A day with no rate, such as a holiday, is skipped, and so
    is a last line the download cut short, which could otherwise read as a different rate."""
    lines = csv_text.splitlines()
    if csv_text and not csv_text.endswith("\n"):
        lines = lines[:-1]
    rows = csv.reader(io.StringIO("\n".join(lines)))
    next(rows, None)
    found = []
    for row in rows:
        if len(row) != 2:
            continue
        try:
            day, rate = date.fromisoformat(row[0]), Decimal(row[1])
        except (ValueError, InvalidOperation):
            continue
        if rate.is_finite():
            found.append((day, rate))
    return found


def current_rate(csv_text: str) -> tuple[Decimal, date]:
    """The latest rate, and the first day of the unbroken run it has held since."""
    rows = observations(csv_text)
    if not rows:
        raise ValueError("the series has no prime rate observations")
    rate, since = rows[-1][1], rows[-1][0]
    if not PLAUSIBLE[0] < rate < PLAUSIBLE[1]:
        raise ValueError(f"{rate} is not a plausible prime rate")
    for day, value in reversed(rows):
        if value != rate:
            break
        since = day
    return rate, since


def compare(recorded: Decimal, csv_text: str) -> dict[str, str]:
    rate, since = current_rate(csv_text)
    return {
        "changed": "true" if rate != recorded else "false",
        "recorded": f"{recorded:.2f}",
        "current": f"{rate:.2f}",
        "since": since.isoformat(),
    }


def recorded_rate() -> Decimal:
    return Decimal(str(json.loads(RECORD.read_text())["rate"]))


def fetch_series() -> str:
    """With Python's own user agent. The server answers a made-up one with nothing at all."""
    with urllib.request.urlopen(SERIES_URL, timeout=30) as response:
        return response.read().decode("utf-8")


def main() -> int:
    """Prints key=value lines for $GITHUB_OUTPUT. A series that can't be read is reported as
    unreadable, so the workflow can say so, but never failed on: a reminder must not turn a run
    red."""
    try:
        result = compare(recorded_rate(), fetch_series())
    except Exception as error:  # noqa: BLE001 - whatever breaks, the run stays green
        print(f"could not read the prime rate series: {error!r}", file=sys.stderr)
        print("changed=false")
        print("unreadable=true")
        return 0
    for key, value in result.items():
        print(f"{key}={value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
