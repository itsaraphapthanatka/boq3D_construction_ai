"""BOQ use cases: generation, override (audited), apply rate card, markup, finalize; ports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Protocol
from uuid import UUID

from boq.application.classification import ClassificationRepository
from boq.application.models import ModelVersionRepository
from boq.application.pricing import RateCardRepository
from boq.application.projects import ProjectRepository
from boq.application.takeoff import ElementRepository
from boq.domain.boq import (
    Boq,
    BoqAlreadyFinalized,
    BoqItem,
    BoqItemNotFound,
    BoqNotFound,
    BoqStatus,
    BoqTotals,
    StaleBoqItem,
    compute_totals,
)
from boq.domain.classification import ClassificationMapping, ClassificationSystemNotFound
from boq.domain.models import ModelNotFound
from boq.domain.pricing import RateCardItem, RateCardNotFound, RateCurrencyMismatch
from boq.domain.projects import ProjectNotFound
from boq.domain.takeoff import QuantityKind


@dataclass(slots=True)
class BoqItemDraft:
    classification_code: str
    classification_title: str
    description: str
    unit: str
    quantity_kind: QuantityKind
    quantity: float
    contributions: list[tuple[UUID, float]]  # (element_id, contribution)


@dataclass(slots=True)
class BoqDraft:
    project_id: UUID
    model_version_id: UUID
    classification_system_id: UUID
    name: str
    currency: str
    items: list[BoqItemDraft]


@dataclass(slots=True)
class BoqApplyResult:
    """Outcome of applying a rate card: how many items got a rate, out of the total."""

    matched_items: int
    total_items: int


@dataclass(slots=True)
class _Bucket:
    quantity: float = 0.0
    contributions: list[tuple[UUID, float]] = field(default_factory=list)


class BoqRepository(ABC):
    @abstractmethod
    async def create(self, draft: BoqDraft, *, actor_id: UUID) -> Boq: ...

    @abstractmethod
    async def get_for_org(self, *, org_id: UUID, boq_id: UUID) -> Boq | None: ...

    @abstractmethod
    async def list_for_project(self, *, org_id: UUID, project_id: UUID) -> list[Boq]: ...

    @abstractmethod
    async def finalize(self, *, boq_id: UUID, actor_id: UUID) -> None: ...

    @abstractmethod
    async def update_markup(
        self,
        *,
        boq_id: UUID,
        overhead_pct: float,
        profit_pct: float,
        contingency_pct: float,
        actor_id: UUID,
    ) -> None: ...

    @abstractmethod
    async def set_rate_card(self, *, boq_id: UUID, rate_card_id: UUID, actor_id: UUID) -> None: ...

    @abstractmethod
    async def delete(self, *, boq_id: UUID) -> None:
        """Delete the BOQ and its items + traceability rows."""


class BoqItemRepository(ABC):
    @abstractmethod
    async def list_for_boq(self, boq_id: UUID, *, limit: int, offset: int) -> list[BoqItem]: ...

    @abstractmethod
    async def list_all_for_boq(self, boq_id: UUID) -> list[BoqItem]: ...

    @abstractmethod
    async def count_for_boq(self, boq_id: UUID) -> int: ...

    @abstractmethod
    async def pricing_summary(self, boq_id: UUID) -> tuple[float, float, float, float, int, int]:
        """Returns (direct_total, labor, material, equipment, priced_count, total_count)."""

    @abstractmethod
    async def get(self, item_id: UUID) -> BoqItem | None: ...

    @abstractmethod
    async def update_override(self, item: BoqItem) -> BoqItem: ...

    @abstractmethod
    async def set_pricing(self, item: BoqItem) -> None:
        """Persist rate/amount/row_version only (not an override — no reason/flag change)."""

    @abstractmethod
    async def list_element_ids(self, item_id: UUID) -> list[UUID]: ...


class AuditLogRepository(ABC):
    @abstractmethod
    async def record(
        self,
        *,
        org_id: UUID,
        actor_id: UUID | None,
        action: str,
        entity_type: str,
        entity_id: UUID,
        before: dict[str, Any],
        after: dict[str, Any],
    ) -> None: ...


class BoqExporterPort(Protocol):
    def to_xlsx(self, boq: Boq, items: list[BoqItem]) -> bytes: ...

    def to_csv(self, boq: Boq, items: list[BoqItem]) -> bytes: ...


def _snapshot(item: BoqItem) -> dict[str, Any]:
    return {
        "description": item.description,
        "quantity": item.quantity,
        "unit": item.unit,
        "rate": item.rate,
        "is_overridden": item.is_overridden,
    }


class BoqService:
    def __init__(
        self,
        *,
        boqs: BoqRepository,
        items: BoqItemRepository,
        audit: AuditLogRepository,
        projects: ProjectRepository,
        models: ModelVersionRepository,
        elements: ElementRepository,
        classification: ClassificationRepository,
        rate_cards: RateCardRepository,
    ) -> None:
        self._boqs = boqs
        self._items = items
        self._audit = audit
        self._projects = projects
        self._models = models
        self._elements = elements
        self._classification = classification
        self._rate_cards = rate_cards

    async def generate(
        self,
        *,
        org_id: UUID,
        project_id: UUID,
        model_version_id: UUID,
        classification_system_id: UUID,
        name: str,
        actor_id: UUID,
    ) -> Boq:
        project = await self._projects.get(org_id=org_id, project_id=project_id)
        if project is None:
            raise ProjectNotFound
        if await self._models.get_for_org(org_id=org_id, model_version_id=model_version_id) is None:
            raise ModelNotFound
        if (
            await self._classification.get_system(
                system_id=classification_system_id, org_id=org_id
            )
            is None
        ):
            raise ClassificationSystemNotFound

        codes = {c.id: c for c in await self._classification.list_codes(classification_system_id)}
        mappings: dict[str, ClassificationMapping] = {}
        for mapping in await self._classification.list_mappings(classification_system_id):
            current = mappings.get(mapping.ifc_type)
            if current is None or mapping.priority > current.priority:
                mappings[mapping.ifc_type] = mapping

        buckets: dict[tuple[str, str, QuantityKind, str], _Bucket] = {}
        for element in await self._elements.list_all_for_model_version(model_version_id):
            mapped = mappings.get(element.ifc_type)
            if mapped is not None and mapped.classification_code_id in codes:
                code_obj = codes[mapped.classification_code_id]
                code, title = code_obj.code, code_obj.title
            else:
                code, title = "UNCLASSIFIED", f"Unclassified ({element.ifc_type})"
            for quantity in element.quantities:
                key = (code, title, quantity.kind, quantity.unit)
                bucket = buckets.setdefault(key, _Bucket())
                bucket.quantity += quantity.value
                bucket.contributions.append((element.id, quantity.value))

        item_drafts = [
            BoqItemDraft(
                classification_code=code,
                classification_title=title,
                description=f"{title} — {kind.value}",
                unit=unit,
                quantity_kind=kind,
                quantity=bucket.quantity,
                contributions=bucket.contributions,
            )
            for (code, title, kind, unit), bucket in sorted(
                buckets.items(), key=lambda kv: (kv[0][0], kv[0][2].value)
            )
        ]
        draft = BoqDraft(
            project_id=project_id,
            model_version_id=model_version_id,
            classification_system_id=classification_system_id,
            name=name,
            currency=project.currency,
            items=item_drafts,
        )
        return await self._boqs.create(draft, actor_id=actor_id)

    async def get(self, *, org_id: UUID, boq_id: UUID) -> Boq:
        boq = await self._boqs.get_for_org(org_id=org_id, boq_id=boq_id)
        if boq is None:
            raise BoqNotFound
        return boq

    async def list_boqs(self, *, org_id: UUID, project_id: UUID) -> list[Boq]:
        return await self._boqs.list_for_project(org_id=org_id, project_id=project_id)

    async def list_items(
        self, *, org_id: UUID, boq_id: UUID, limit: int, offset: int
    ) -> list[BoqItem]:
        await self.get(org_id=org_id, boq_id=boq_id)
        return await self._items.list_for_boq(boq_id, limit=limit, offset=offset)

    async def count_items(self, *, org_id: UUID, boq_id: UUID) -> int:
        await self.get(org_id=org_id, boq_id=boq_id)
        return await self._items.count_for_boq(boq_id)

    async def item_element_ids(
        self, *, org_id: UUID, boq_id: UUID, item_id: UUID
    ) -> list[UUID]:
        await self.get(org_id=org_id, boq_id=boq_id)
        item = await self._items.get(item_id)
        if item is None or item.boq_id != boq_id:
            raise BoqItemNotFound
        return await self._items.list_element_ids(item_id)

    async def override_item(
        self,
        *,
        org_id: UUID,
        boq_id: UUID,
        item_id: UUID,
        actor_id: UUID,
        row_version: int,
        override_reason: str,
        quantity: float | None = None,
        description: str | None = None,
        rate: float | None = None,
    ) -> BoqItem:
        boq = await self.get(org_id=org_id, boq_id=boq_id)
        if boq.status is BoqStatus.final:
            raise BoqAlreadyFinalized
        item = await self._items.get(item_id)
        if item is None or item.boq_id != boq_id:
            raise BoqItemNotFound
        if item.row_version != row_version:
            raise StaleBoqItem
        before = _snapshot(item)
        if quantity is not None:
            item.quantity = quantity
        if description is not None:
            item.description = description
        if rate is not None:
            item.rate = rate
        item.is_overridden = True
        item.override_reason = override_reason
        item.amount = item.quantity * item.rate if item.rate is not None else None
        if rate is not None:
            # Overriding the rate replaces any built-up split with a single (flat) rate. A
            # quantity-only override keeps the per-unit split — it still scales correctly.
            item.labor_rate = item.material_rate = item.equipment_rate = None
        item.row_version += 1
        updated = await self._items.update_override(item)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="boq_item.override",
            entity_type="boq_item",
            entity_id=item_id,
            before=before,
            after=_snapshot(updated),
        )
        return updated

    async def apply_rate_card(
        self, *, org_id: UUID, boq_id: UUID, rate_card_id: UUID, actor_id: UUID
    ) -> BoqApplyResult:
        boq = await self.get(org_id=org_id, boq_id=boq_id)
        if boq.status is BoqStatus.final:
            raise BoqAlreadyFinalized
        card = await self._rate_cards.get_for_org(org_id=org_id, rate_card_id=rate_card_id)
        if card is None:
            raise RateCardNotFound
        if card.currency != boq.currency:
            raise RateCurrencyMismatch
        lines = await self._rate_cards.list_items(rate_card_id)
        # Exact (code, unit) wins; a unit-agnostic line (unit is None) is the per-code fallback.
        exact: dict[tuple[str, str], RateCardItem] = {
            (line.classification_code, line.unit): line
            for line in lines
            if line.unit is not None
        }
        wildcard: dict[str, RateCardItem] = {
            line.classification_code: line for line in lines if line.unit is None
        }
        items = await self._items.list_all_for_boq(boq_id)
        matched = 0
        for item in items:
            line = exact.get((item.classification_code, item.unit))
            if line is None:
                line = wildcard.get(item.classification_code)
            if line is None:
                continue
            item.rate = line.rate
            item.amount = item.quantity * line.rate
            # Snapshot the built-up L/M/E split when the line has one; a flat line leaves the
            # components NULL so the amount rolls up as "unallocated" (ADR-017).
            if line.labor or line.material or line.equipment:
                item.labor_rate, item.material_rate, item.equipment_rate = (
                    line.labor,
                    line.material,
                    line.equipment,
                )
            else:
                item.labor_rate = item.material_rate = item.equipment_rate = None
            item.row_version += 1
            await self._items.set_pricing(item)
            matched += 1
        await self._boqs.set_rate_card(boq_id=boq_id, rate_card_id=rate_card_id, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="boq.apply_rate_card",
            entity_type="boq",
            entity_id=boq_id,
            before={"rate_card_id": str(boq.rate_card_id) if boq.rate_card_id else None},
            after={
                "rate_card_id": str(rate_card_id),
                "matched_items": matched,
                "total_items": len(items),
            },
        )
        return BoqApplyResult(matched_items=matched, total_items=len(items))

    async def set_markup(
        self,
        *,
        org_id: UUID,
        boq_id: UUID,
        actor_id: UUID,
        overhead_pct: float,
        profit_pct: float,
        contingency_pct: float,
    ) -> Boq:
        boq = await self.get(org_id=org_id, boq_id=boq_id)
        if boq.status is BoqStatus.final:
            raise BoqAlreadyFinalized
        before = {
            "overhead_pct": boq.overhead_pct,
            "profit_pct": boq.profit_pct,
            "contingency_pct": boq.contingency_pct,
        }
        await self._boqs.update_markup(
            boq_id=boq_id,
            overhead_pct=overhead_pct,
            profit_pct=profit_pct,
            contingency_pct=contingency_pct,
            actor_id=actor_id,
        )
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="boq.set_markup",
            entity_type="boq",
            entity_id=boq_id,
            before=before,
            after={
                "overhead_pct": overhead_pct,
                "profit_pct": profit_pct,
                "contingency_pct": contingency_pct,
            },
        )
        return await self.get(org_id=org_id, boq_id=boq_id)

    async def totals(self, *, org_id: UUID, boq_id: UUID) -> BoqTotals:
        boq = await self.get(org_id=org_id, boq_id=boq_id)
        direct_total, labor, material, equipment, priced, total = await self._items.pricing_summary(
            boq_id
        )
        return compute_totals(
            currency=boq.currency,
            direct_total=direct_total,
            priced_item_count=priced,
            unpriced_item_count=total - priced,
            markup=boq.markup,
            labor_total=labor,
            material_total=material,
            equipment_total=equipment,
        )

    async def finalize(self, *, org_id: UUID, boq_id: UUID, actor_id: UUID) -> Boq:
        boq = await self.get(org_id=org_id, boq_id=boq_id)
        if boq.status is BoqStatus.final:
            raise BoqAlreadyFinalized
        await self._boqs.finalize(boq_id=boq_id, actor_id=actor_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="boq.finalize",
            entity_type="boq",
            entity_id=boq_id,
            before={"status": BoqStatus.draft.value},
            after={"status": BoqStatus.final.value},
        )
        return await self.get(org_id=org_id, boq_id=boq_id)

    async def delete_boq(self, *, org_id: UUID, boq_id: UUID, actor_id: UUID) -> None:
        # Allowed for draft and final (finalize locks edits, not deletion); audited either way.
        boq = await self.get(org_id=org_id, boq_id=boq_id)
        await self._audit.record(
            org_id=org_id,
            actor_id=actor_id,
            action="boq.delete",
            entity_type="boq",
            entity_id=boq_id,
            before={"name": boq.name, "status": boq.status.value, "item_count": boq.item_count},
            after={},
        )
        await self._boqs.delete(boq_id=boq_id)
