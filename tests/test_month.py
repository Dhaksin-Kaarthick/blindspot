import pytest

from blindspot.generate import DEFAULT_RATES, LOOKALIKES, generate_month
from blindspot.month import Month, gst_on


@pytest.mark.parametrize("batching", ["daily", "single"])
def test_every_settlement_ties_to_its_bank_line(batching):
    m, _ = generate_month(1, batching=batching, lookalikes=frozenset())
    assert len(m.payments) == 214
    for s in m.settlements:
        assert [b.amount for b in m.bank_for(s)] == [m.net(s.id)]


def test_batching_controls_settlement_size():
    daily, _ = generate_month(1, batching="daily")
    single, _ = generate_month(1, batching="single")
    assert len(daily.settlements) < 30
    assert len(single.settlements) == 214


def test_same_seed_same_month_and_file_round_trip(tmp_path):
    m, _ = generate_month(1)
    m.save(tmp_path / "m.json")
    assert Month.load(tmp_path / "m.json") == m == generate_month(1)[0]
    assert m != generate_month(2)[0]


def test_missing_refund_list_and_rates_survive_the_file(tmp_path):
    from dataclasses import replace
    m = replace(generate_month(1)[0], refunds=None, rates=None)
    m.save(tmp_path / "m.json")
    assert Month.load(tmp_path / "m.json") == m


def test_fee_and_gst_rounding():
    assert DEFAULT_RATES.fee(100_050, "card") == 2001
    assert DEFAULT_RATES.fee(99, "netbanking") == 1500
    assert gst_on(2001) == 360


def test_lookalikes_are_present_and_listed():
    m, looks = generate_month(1)
    assert set(looks) == LOOKALIKES and all(looks.values())
    held = [s for s in m.settlements if s.status == "on_hold"]
    assert held and all(not m.bank_for(s) for s in held)


@pytest.mark.parametrize("batching", ["daily", "single"])
def test_all_money_is_int_and_every_credit_is_positive(batching):
    m, _ = generate_month(1, batching=batching)
    assert all(type(v) is int for l in m.lines for v in (l.gross, l.fee, l.gst, l.net))
    assert all(b.amount > 0 for b in m.bank)


@pytest.mark.parametrize("payments", [6, 12, 40])
def test_recent_settlement_is_recent_even_in_a_small_month(payments):
    for seed in range(20):
        m, _ = generate_month(seed, payments=payments)
        unpaid = [s for s in m.settlements if s.status == "settled" and not m.bank_for(s)]
        assert all((m.as_of - s.settled_on).days <= 4 for s in unpaid)


def test_rupees_use_indian_grouping():
    from blindspot.month import rupees
    assert [rupees(v) for v in (0, 5, 99_999, 12_345_678, 1_234_567_890, -150)] == \
        ["₹0.00", "₹0.05", "₹999.99", "₹1,23,456.78", "₹1,23,45,678.90", "-₹1.50"]
