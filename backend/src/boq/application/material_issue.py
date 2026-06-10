"""Material issue → cost (ADR-026): issuing stock to a project consumes inventory and books an
actual cost. The issued value is the item's moving-average unit cost at issue time; it posts a
``material`` Cost Control actual against a budget line — closing the loop purchase → stock → consume
→ cost (the reverse of the goods-receipt auto stock-in)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from boq.application.boq import AuditLogRepository
from boq.application.cost_control import CostControlRepository, CostEntryDraft
from boq.application.inventory import StockService
from boq.domain.cost_control import (
    CostCategory,
    CostControlLineNotFound,
    CostControlNotFound,
    CostEntry,
)
from boq.domain.inventory import InsufficientStock, StockMoveKind


@dataclass(slots=True)
class MaterialIssue:
    """The outcome of issuing material to a cost control: the stock drawn down + the cost booked."""

    cost_entry: CostEntry
    item_id: UUID
    warehouse_id: UUID
    quantity: float
    unit_cost: float
    amount: float


class MaterialIssueService:
    def __init__(
        self,
        *,
        stock: StockService,
        cost_controls: CostControlRepository,
        audit: AuditLogRepository,
    ) -> None:
        self._stock = stock
        self._cost_controls = cost_controls
        self._audit = audit

    async def issue_to_cost_control(
        self,
        *,
        org_id: UUID,
        cost_control_id: UUID,
        cost_control_line_id: UUID,
        item_id: UUID,
        warehouse_id: UUID,
        quantity: float,
        occurred_on: date | None,
        note: str,
        actor_id: UUID,
    ) -> MaterialIssue:
        if quantity <= 0:
            raise InsufficientStock
        cost_control = await self._cost_controls.get_for_org(
            org_id=org_id, cost_control_id=cost_control_id
        )
        if cost_control is None:
            raise CostControlNotFound
        line = await self._cost_controls.get_line(cost_control_line_id)
        if line is None or line.cost_control_id != cost_control_id:
            raise CostControlLineNotFound

        # Value the issue at the item's current moving-average cost, and refuse to drive on-hand
        # negative (an ERP control). Levels are derived by replaying the ledger.
        levels = await self._stock.stock_report(org_id=org_id)
        level = next(
            (lvl for lvl in levels if lvl.item_id == item_id and lvl.warehouse_id == warehouse_id),
            None,
        )
        if level is None or level.on_hand < quantity:
            raise InsufficientStock
        unit_cost = level.avg_cost
        amount = round(quantity * unit_cost, 2)

        # Draw stock down (validates item/warehouse + audits the move).
        move = await self._stock.record_move(
            org_id=org_id,
            item_id=item_id,
            warehouse_id=warehouse_id,
            kind=StockMoveKind.issue,
            quantity=quantity,
            unit_cost=None,
            occurred_on=occurred_on,
            note=note,
            actor_id=actor_id,
            reference=f"Issue to {cost_control.name}",
        )
        # Book the consumed value as a Cost Control actual (material).
        entry = await self._cost_controls.add_cost_entry(
            cost_control_id=cost_control_id,
            draft=CostEntryDraft(
                cost_control_line_id=cost_control_line_id,
                category=CostCategory.material,
                description=note or f"Material issue ({quantity:g} × {unit_cost:g})",
                amount=amount,
                occurred_on=occurred_on,
            ),
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="material_issue.to_cost_control",
            entity_type="cost_entry",
            entity_id=entry.id,
            before={},
            after={
                "cost_control_id": str(cost_control_id),
                "stock_move_id": str(move.id),
                "item_id": str(item_id),
                "quantity": quantity,
                "unit_cost": unit_cost,
                "amount": amount,
            },
        )
        return MaterialIssue(
            cost_entry=entry,
            item_id=item_id,
            warehouse_id=warehouse_id,
            quantity=quantity,
            unit_cost=unit_cost,
            amount=amount,
        )
