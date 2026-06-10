from __future__ import annotations

from datetime import date
from uuid import uuid4

from boq.application.earned_value import compute_earned_value
from boq.domain.twin import BaselinePoint, planned_pct_at


def test_earned_value_under_cost() -> None:
    # 50% complete on a 1000 budget → EV 500; actual 400 → CV +100, CPI 1.25 (getting value).
    ev = compute_earned_value(
        overall_progress=50.0, planned_progress=40.0, budget=1000.0, actual=400.0, currency="USD"
    )
    assert ev.earned_value == 500.0
    assert ev.cost_variance == 100.0
    assert ev.cpi == 1.25


def test_earned_value_over_cost() -> None:
    # 40% done but 600 spent → EV 400, CV −200, CPI 0.6667 (< 1 ⇒ over cost).
    ev = compute_earned_value(
        overall_progress=40.0, planned_progress=50.0, budget=1000.0, actual=600.0, currency="USD"
    )
    assert ev.earned_value == 400.0
    assert ev.cost_variance == -200.0
    assert ev.cpi is not None
    assert ev.cpi < 1.0


def test_earned_value_zero_actual_has_no_cpi() -> None:
    ev = compute_earned_value(
        overall_progress=10.0, planned_progress=0.0, budget=1000.0, actual=0.0, currency="USD"
    )
    assert ev.earned_value == 100.0
    assert ev.cost_variance == 100.0
    assert ev.cpi is None


def test_schedule_ahead_of_plan() -> None:
    # EV 500 vs PV 400 → SV +100, SPI 1.25 (ahead of schedule).
    ev = compute_earned_value(
        overall_progress=50.0, planned_progress=40.0, budget=1000.0, actual=500.0, currency="USD"
    )
    assert ev.planned_value == 400.0
    assert ev.schedule_variance == 100.0
    assert ev.spi == 1.25


def test_schedule_behind_plan() -> None:
    # EV 300 vs PV 500 → SV −200, SPI 0.6 (behind schedule).
    ev = compute_earned_value(
        overall_progress=30.0, planned_progress=50.0, budget=1000.0, actual=300.0, currency="USD"
    )
    assert ev.planned_value == 500.0
    assert ev.schedule_variance == -200.0
    assert ev.spi == 0.6


def test_no_baseline_has_no_spi() -> None:
    # planned_progress 0 (no baseline) ⇒ PV 0 ⇒ SV = EV, SPI undefined.
    ev = compute_earned_value(
        overall_progress=30.0, planned_progress=0.0, budget=1000.0, actual=300.0, currency="USD"
    )
    assert ev.planned_value == 0.0
    assert ev.schedule_variance == 300.0
    assert ev.spi is None


def _pt(d: str, pct: float) -> BaselinePoint:
    return BaselinePoint(
        id=uuid4(), project_id=uuid4(), planned_on=date.fromisoformat(d), planned_pct=pct
    )


def test_planned_pct_empty_baseline_is_zero() -> None:
    assert planned_pct_at([], date(2026, 6, 10)) == 0.0


def test_planned_pct_interpolates_between_points() -> None:
    pts = [_pt("2026-01-01", 0.0), _pt("2026-12-31", 100.0)]
    # 2026-07-02 is day 182 of a 364-day span → ~50%.
    assert round(planned_pct_at(pts, date(2026, 7, 2)), 1) == 50.0


def test_planned_pct_clamps_outside_range() -> None:
    pts = [_pt("2026-03-01", 10.0), _pt("2026-09-01", 90.0)]
    assert planned_pct_at(pts, date(2026, 1, 1)) == 10.0  # before first point
    assert planned_pct_at(pts, date(2026, 12, 1)) == 90.0  # after last point


def test_planned_pct_unsorted_points_are_ordered() -> None:
    pts = [_pt("2026-12-31", 100.0), _pt("2026-01-01", 0.0)]
    assert planned_pct_at(pts, date(2026, 1, 1)) == 0.0
    assert planned_pct_at(pts, date(2026, 12, 31)) == 100.0
