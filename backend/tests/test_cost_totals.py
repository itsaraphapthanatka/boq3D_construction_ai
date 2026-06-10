"""Unit tests for the pure cost roll-up (no DB)."""

from __future__ import annotations

from uuid import uuid4

from boq.domain.boq import BoqItem, BoqMarkup, compute_totals, sum_line_amounts
from boq.domain.takeoff import QuantityKind


def test_compute_totals_no_markup() -> None:
    totals = compute_totals(
        currency="USD",
        direct_total=1000.0,
        priced_item_count=3,
        unpriced_item_count=0,
        markup=BoqMarkup(),
    )
    assert totals.contingency_amount == 0.0
    assert totals.overhead_amount == 0.0
    assert totals.profit_amount == 0.0
    assert totals.grand_total == 1000.0


def test_compute_totals_compounds_in_order() -> None:
    # 1000 → +10% contingency = 1100 → +5% overhead = 1155 → +8% profit = 1247.4
    totals = compute_totals(
        currency="USD",
        direct_total=1000.0,
        priced_item_count=2,
        unpriced_item_count=1,
        markup=BoqMarkup(overhead_pct=5.0, profit_pct=8.0, contingency_pct=10.0),
    )
    assert abs(totals.contingency_amount - 100.0) < 1e-9
    assert abs(totals.overhead_amount - 55.0) < 1e-9
    assert abs(totals.profit_amount - 92.4) < 1e-9
    assert abs(totals.grand_total - 1247.4) < 1e-9
    assert totals.unpriced_item_count == 1


def _item(amount: float | None) -> BoqItem:
    return BoqItem(
        id=uuid4(),
        boq_id=uuid4(),
        classification_code="B2010",
        classification_title="Walls",
        description="",
        unit="m3",
        quantity_kind=QuantityKind.volume,
        source_quantity=1.0,
        quantity=1.0,
        is_overridden=False,
        override_reason=None,
        rate=None,
        amount=amount,
        row_version=1,
    )


def test_sum_line_amounts_counts_priced_and_unpriced() -> None:
    direct, priced, unpriced = sum_line_amounts([_item(100.0), _item(None), _item(50.0)])
    assert direct == 150.0
    assert priced == 2
    assert unpriced == 1
