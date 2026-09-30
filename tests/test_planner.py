from datetime import datetime, timedelta, timezone

import pytest

from offpeak.planner import SLOT, Slot, candidate_windows, make_plan, merge, rank, summary
from offpeak.sources import normalise_postcode, outward_code

T0 = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)


def slots_from(prices, carbon=None):
    carbon = carbon or [100] * len(prices)
    return [Slot(T0 + i * SLOT, p, c) for i, (p, c) in enumerate(zip(prices, carbon))]


def test_picks_cheapest_two_hour_window():
    slots = slots_from([30, 30, 5, 6, 4, 7, 30, 30])
    plan = make_plan(slots, hours=2, kwh=1, objective="price")
    assert plan.best.start == T0 + 2 * SLOT
    assert plan.best.avg_price == pytest.approx(5.5)


def test_carbon_objective_can_differ_from_price():
    slots = slots_from([1, 1, 50, 50], carbon=[300, 300, 20, 20])
    assert make_plan(slots, 1, 1, "price").best.start == T0
    assert make_plan(slots, 1, 1, "carbon").best.start == T0 + 2 * SLOT


def test_balanced_prefers_good_on_both():
    slots = slots_from([1, 20, 10], carbon=[300, 20, 60])
    windows = candidate_windows(slots, 0.5, "balanced")
    assert rank(windows, "balanced")[0].start == T0 + 2 * SLOT


def test_windows_skip_gaps_in_data():
    slots = slots_from([10, 10, 10])
    slots[2] = Slot(T0 + 5 * SLOT, 1, 100)  # a gap between slot 1 and this one
    windows = candidate_windows(slots, 1, "price")
    assert [w.start for w in windows] == [T0]


def test_missing_price_is_ignored_for_carbon_only():
    slots = slots_from([None, None], carbon=[50, 60])
    assert candidate_windows(slots, 1, "price") == []
    assert len(candidate_windows(slots, 1, "carbon")) == 1


def test_finish_by_limits_windows():
    slots = slots_from([30, 30, 1, 1])
    plan = make_plan(slots, 1, 1, "price", finish_by=T0 + 2 * SLOT)
    assert plan.best.start == T0


def test_now_mid_slot_counts_current_slot():
    slots = slots_from([10, 1, 20])
    plan = make_plan(slots, 0.5, 1, "price", now=T0 + timedelta(minutes=10))
    assert plan.now.start == T0
    assert plan.best.start == T0 + SLOT


def test_negative_prices_say_you_get_paid():
    slots = slots_from([20, 20, -5, -5])
    plan = make_plan(slots, 1, 2, "price", now=T0)
    text = summary(plan, "Washing machine", "London")
    assert "you get paid" in text
    assert "Saves" in text


def test_carbon_plan_without_prices_says_not_published():
    slots = slots_from([None, None, None], carbon=[200, 50, 300])
    text = summary(make_plan(slots, 0.5, 1, "carbon", now=T0), "Dishwasher", "London")
    assert "price not published yet" in text


def test_tiny_saving_is_not_reported():
    slots = slots_from([20.0, 19.9])
    text = summary(make_plan(slots, 0.5, 1, "price", now=T0), "Dishwasher", "London")
    assert "Saves" not in text


def test_alternatives_do_not_overlap_best():
    slots = slots_from([1, 2, 3, 4, 5, 6, 7, 8])
    plan = make_plan(slots, 1, 1, "price")
    for alt in plan.alternatives:
        assert alt.start >= plan.best.end or alt.end <= plan.best.start


def test_no_plan_when_run_is_too_long():
    assert make_plan(slots_from([1, 2]), 3, 1) is None


def test_merge_orders_and_combines():
    later, earlier = T0 + SLOT, T0
    slots = merge({later: 2.0, earlier: 1.0}, {earlier: 100})
    assert [s.start for s in slots] == [earlier, later]
    assert slots[1].carbon is None


@pytest.mark.parametrize("raw, expected", [
    ("sw1a1aa", "SW1A 1AA"), ("M1 1AE", "M1 1AE"), ("  eh1  1yz ", "EH1 1YZ"),
])
def test_postcode_normalising(raw, expected):
    assert normalise_postcode(raw) == expected


def test_bad_postcode_rejected():
    with pytest.raises(ValueError):
        normalise_postcode("hello")


def test_outward_code():
    assert outward_code("sw1a 1aa") == "SW1A"
