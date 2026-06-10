"""BOQ export adapter (BoqExporterPort): XLSX via openpyxl, CSV via stdlib.

Each export ends with a cost summary — direct total plus the markup breakdown and grand
total — computed from the BOQ's markup (see ADR-015).
"""

from __future__ import annotations

import csv
import io

from openpyxl import Workbook

from boq.domain.boq import Boq, BoqItem, BoqTotals, compute_totals, sum_line_amounts

_HEADERS = [
    "Code",
    "Description",
    "Unit",
    "Quantity",
    "Source Qty",
    "Rate",
    "Amount",
    "Overridden",
]


def _row(item: BoqItem) -> list[object]:
    return [
        item.classification_code,
        item.description,
        item.unit,
        item.quantity,
        item.source_quantity,
        item.rate,
        item.amount,
        "yes" if item.is_overridden else "",
    ]


def _totals(boq: Boq, items: list[BoqItem]) -> BoqTotals:
    direct_total, priced, unpriced = sum_line_amounts(items)
    return compute_totals(
        currency=boq.currency,
        direct_total=direct_total,
        priced_item_count=priced,
        unpriced_item_count=unpriced,
        markup=boq.markup,
    )


def _summary(boq: Boq, totals: BoqTotals) -> list[tuple[str, float]]:
    return [
        ("Direct total", totals.direct_total),
        (f"Contingency ({boq.contingency_pct:g}%)", totals.contingency_amount),
        (f"Overhead ({boq.overhead_pct:g}%)", totals.overhead_amount),
        (f"Profit ({boq.profit_pct:g}%)", totals.profit_amount),
        (f"Grand total ({boq.currency})", totals.grand_total),
    ]


class BoqExporter:
    def to_xlsx(self, boq: Boq, items: list[BoqItem]) -> bytes:
        totals = _totals(boq, items)
        workbook = Workbook()
        sheet = workbook.active
        assert sheet is not None
        sheet.title = "BOQ"
        sheet.append([f"BOQ: {boq.name} ({boq.status.value})"])
        sheet.append([f"Currency: {boq.currency}"])
        sheet.append([])
        sheet.append(_HEADERS)
        for item in items:
            sheet.append(_row(item))
        sheet.append([])
        for label, value in _summary(boq, totals):
            sheet.append([label, value])
        buffer = io.BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    def to_csv(self, boq: Boq, items: list[BoqItem]) -> bytes:
        totals = _totals(boq, items)
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(_HEADERS)
        for item in items:
            writer.writerow(
                [
                    item.classification_code,
                    item.description,
                    item.unit,
                    item.quantity,
                    item.source_quantity,
                    "" if item.rate is None else item.rate,
                    "" if item.amount is None else item.amount,
                    "yes" if item.is_overridden else "",
                ]
            )
        writer.writerow([])
        for label, value in _summary(boq, totals):
            writer.writerow([label, value])
        return buffer.getvalue().encode("utf-8")
