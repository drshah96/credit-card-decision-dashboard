"""The prime-rate reminder reads the Fed's series correctly and never fails a run."""

import csv
import http.client
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from backend.scripts import check_prime_rate
from backend.scripts.check_prime_rate import RECORD, compare, current_rate, observations

ROOT = Path(__file__).parents[2]
SERIES = """observation_date,DPRIME
2026-10-27,6.75
2026-10-28,7.00
2026-11-26,.
2026-12-09,7.00
2026-12-10,7.25
2026-12-11,7.25
2026-12-14,7.25
"""


def test_the_current_rate_is_the_latest_one_and_the_day_it_began():
    assert current_rate(SERIES) == (Decimal("7.25"), date(2026, 12, 10))


def test_a_holiday_row_is_skipped_not_read_as_a_rate():
    days = [day for day, _ in observations(SERIES)]
    assert date(2026, 11, 26) not in days
    assert len(days) == 6


def test_a_move_since_the_catalog_was_priced_is_flagged():
    assert compare(Decimal("7.00"), SERIES) == {
        "changed": "true",
        "recorded": "7.00",
        "current": "7.25",
        "since": "2026-12-10",
    }


def test_the_same_rate_is_not_flagged_however_it_is_written():
    assert compare(Decimal("7.25"), SERIES)["changed"] == "false"
    assert compare(Decimal("7.250"), SERIES)["changed"] == "false"


def test_a_cut_is_flagged_as_much_as_a_rise():
    assert compare(Decimal("7.50"), SERIES)["changed"] == "true"


def test_an_empty_series_is_an_error_not_a_silent_no_change():
    with pytest.raises(ValueError, match="no prime rate observations"):
        current_rate("observation_date,DPRIME\n")


@pytest.mark.parametrize(
    "error",
    [
        OSError("network is down"),
        http.client.IncompleteRead(b"observation_date,DPR"),
        csv.Error("field larger than field limit"),
        KeyError("rate"),
        ValueError("the series has no prime rate observations"),
    ],
)
def test_nothing_that_goes_wrong_fails_the_run(monkeypatch, capsys, error):
    def broken():
        raise error

    monkeypatch.setattr(check_prime_rate, "fetch_series", broken)
    assert check_prime_rate.main() == 0
    out = capsys.readouterr()
    assert out.out.splitlines() == ["changed=false", "unreadable=true"]
    assert "could not read the prime rate series" in out.err


def test_a_malformed_record_is_reported_as_unreadable_not_raised(monkeypatch, capsys, tmp_path):
    record = tmp_path / "prime_rate.json"
    record.write_text('{"rate": "seven"}')
    monkeypatch.setattr(check_prime_rate, "RECORD", record)
    monkeypatch.setattr(check_prime_rate, "fetch_series", lambda: SERIES)
    assert check_prime_rate.main() == 0
    assert capsys.readouterr().out.splitlines() == ["changed=false", "unreadable=true"]


def test_a_last_line_cut_short_is_dropped_not_read_as_a_new_rate():
    cut = SERIES.rstrip("\n")[:-1]
    assert cut.endswith("2026-12-14,7.2")
    assert current_rate(cut) == (Decimal("7.25"), date(2026, 12, 10))
    assert compare(Decimal("7.25"), cut)["changed"] == "false"


def test_a_value_that_is_not_a_number_is_skipped():
    assert current_rate(SERIES + "2026-12-15,NaN\n2026-12-16,Infinity\n")[0] == Decimal("7.25")


def test_an_implausible_rate_is_an_error_not_a_reminder():
    with pytest.raises(ValueError, match="not a plausible prime rate"):
        current_rate(SERIES + "2026-12-15,725\n")


def test_the_series_is_fetched_with_pythons_own_user_agent(monkeypatch):
    """The server answered a custom agent with an empty body, so the reminder could never fire."""
    seen = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self):
            return SERIES.encode()

    def urlopen(target, timeout):
        seen.append((target, timeout))
        return Response()

    monkeypatch.setattr(check_prime_rate.urllib.request, "urlopen", urlopen)
    assert check_prime_rate.fetch_series() == SERIES
    assert seen == [(check_prime_rate.SERIES_URL, 30)]


def test_main_prints_one_line_per_output_the_workflow_reads(monkeypatch, capsys):
    monkeypatch.setattr(check_prime_rate, "fetch_series", lambda: SERIES)
    monkeypatch.setattr(check_prime_rate, "recorded_rate", lambda: Decimal("7.00"))
    assert check_prime_rate.main() == 0
    assert capsys.readouterr().out.splitlines() == [
        "changed=true",
        "recorded=7.00",
        "current=7.25",
        "since=2026-12-10",
    ]


def test_the_recorded_rate_is_well_formed():
    record = json.loads(RECORD.read_text())
    assert set(record) == {"rate", "effective", "rates_checked_on"}
    assert 0 < record["rate"] < 25
    assert date.fromisoformat(record["effective"]) <= date.fromisoformat(record["rates_checked_on"])
    assert check_prime_rate.recorded_rate() == Decimal(str(record["rate"]))


def test_the_workflow_runs_this_script_and_reads_its_outputs():
    workflow = (ROOT / ".github" / "workflows" / "prime-rate.yml").read_text()
    assert "python3 backend/scripts/check_prime_rate.py" in workflow
    for output in ("changed", "unreadable", "recorded", "current", "since"):
        assert f"steps.prime.outputs.{output}" in workflow
    assert "backend/data/prime_rate.json" in workflow
