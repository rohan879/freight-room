from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from bol_utils import make_lane_key
from models import BolLaneImporterIndex, BolRecord


@dataclass(frozen=True)
class AffectedPartyMatch:
    importer_name: str
    cargo_desc: str | None
    bol_ref: str | None
    inferred: bool
    basis: str
    source: str
    source_url: str | None


def _vessel_name(vessel: Any) -> str | None:
    if vessel is None:
        return None
    if isinstance(vessel, str):
        return vessel
    if isinstance(vessel, dict):
        return vessel.get("name") or vessel.get("vessel_name")
    return getattr(vessel, "name", None) or getattr(vessel, "vessel_name", None)


def _dedupe(matches: list[AffectedPartyMatch], limit: int) -> list[AffectedPartyMatch]:
    seen: set[str] = set()
    deduped: list[AffectedPartyMatch] = []
    for match in matches:
        key = match.importer_name.upper()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(match)
        if len(deduped) >= limit:
            break
    return deduped


async def resolve_affected_parties(
    session: AsyncSession,
    vessel: Any,
    voyage: str | None = None,
    *,
    carrier: str | None = None,
    arrival_port: str | None = None,
    foreign_port: str | None = None,
    pre_arrival: bool = True,
    limit: int = 25,
) -> list[AffectedPartyMatch]:
    vessel_name = _vessel_name(vessel)
    matches: list[AffectedPartyMatch] = []
    if not any([vessel_name, carrier, arrival_port, foreign_port]):
        return []

    if vessel_name:
        query: Select[tuple[BolRecord]] = select(BolRecord).where(BolRecord.vessel_name.ilike(vessel_name))
        if voyage:
            query = query.where(BolRecord.voyage == voyage)
        query = query.order_by(BolRecord.arrival_date.desc().nullslast()).limit(limit * 3)
        rows = (await session.execute(query)).scalars().all()
        for row in rows:
            basis = f"Public BoL record for vessel {row.vessel_name or vessel_name}"
            if row.voyage:
                basis += f", voyage {row.voyage}"
            if pre_arrival:
                basis += "; using historical/pre-arrival association, so this is an inference"
            matches.append(
                AffectedPartyMatch(
                    importer_name=row.importer_name,
                    cargo_desc=row.cargo_desc,
                    bol_ref=row.bol_ref,
                    inferred=pre_arrival,
                    basis=basis,
                    source=row.source,
                    source_url=row.source_url,
                )
            )

    if len(matches) < limit:
        lane_key = make_lane_key(carrier, foreign_port, arrival_port)
        index_query = select(BolLaneImporterIndex)
        filters = []
        if lane_key:
            filters.append(BolLaneImporterIndex.lane_key == lane_key)
        if vessel_name:
            filters.append(BolLaneImporterIndex.vessel_name.ilike(vessel_name))
        if carrier:
            filters.append(BolLaneImporterIndex.carrier.ilike(carrier))
        if arrival_port:
            filters.append(BolLaneImporterIndex.arrival_port.ilike(arrival_port))
        if filters:
            index_query = index_query.where(or_(*filters))
        else:
            return _dedupe(matches, limit)
        index_query = index_query.order_by(BolLaneImporterIndex.shipment_count.desc()).limit(limit * 3)

        index_rows = (await session.execute(index_query)).scalars().all()
        for row in index_rows:
            basis = (
                f"{row.importer_name} appeared in {row.shipment_count} public BoL record(s) "
                "for this historical vessel/lane pattern; pre-arrival association is inferred"
            )
            matches.append(
                AffectedPartyMatch(
                    importer_name=row.importer_name,
                    cargo_desc=None,
                    bol_ref=row.sample_bol_ref,
                    inferred=True,
                    basis=basis,
                    source=row.source,
                    source_url=None,
                )
            )

    return _dedupe(matches, limit)
