from dataclasses import replace

from blindspot import catalogue
from blindspot.cli import main
from blindspot.evaluate import evaluate


def test_all_known_errors_found_without_false_alarms():
    r = evaluate(range(1, 4))
    assert (r["true"], r["found"], r["false_alarms"], r["rupees_wrongly_flagged"]) == (90, 90, 0, 0)
    assert r["precision"] == r["recall"] == 1.0
    assert set(r["types"]) == set(catalogue.CATALOGUE) and r["types"]["bank_short"] == {"true": 9, "found": 9}


def test_a_broken_check_shows_up_as_lower_recall(monkeypatch):
    broken = replace(catalogue.CATALOGUE["gst_wrong"], check=lambda month: [])
    monkeypatch.setitem(catalogue.CATALOGUE, "gst_wrong", broken)
    r = evaluate(range(1, 4))
    assert r["recall"] == 0.9 and r["types"]["gst_wrong"]["found"] == 0


def test_a_check_that_flags_honest_cases_shows_up_as_lower_precision(monkeypatch):
    real = catalogue.CATALOGUE["bank_missing"]
    monkeypatch.setattr(catalogue, "WAIT_BANK_DAYS", -1)
    r = evaluate(range(1, 4))
    assert real and r["precision"] < 1.0 and r["rupees_wrongly_flagged"] > 0


def test_command_prints_the_numbers(capsys):
    assert main(["evaluate", "--seeds", "1-2"]) == 0
    assert "60 of 60" in capsys.readouterr().out
