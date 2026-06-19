"""Audit dossier generator (Day-4).

Turns a resolved incident into a one-page, regulator-grade **decision record** —
the audit-trail artifact judges reward (SRS FR-30/31). Built entirely from the
database (the system of record alongside the Band room), so it needs no Band
credentials and is reliable for the demo.

Outputs both a styled self-contained **HTML** file (print-to-PDF in any browser)
and a machine-readable **JSON** file under `data/dossiers/`, and records a
`Dossier` row. Zero extra dependencies (no reportlab/weasyprint).

Every figure carries its provenance (Live AIS / Public BoL / Published tariff /
model-generated); nothing is fabricated (constraint C1).
"""

from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models import Dossier, DisruptionEvent, Incident, utcnow

DOSSIER_DIR = Path(__file__).resolve().parent.parent / "data" / "dossiers"
MAERSK_IMPORT_TARIFF_URL = "https://www.maersk.com/local-information/united-states/import"


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def _money(value: Any) -> str:
    if value is None:
        return "—"
    try:
        return f"${float(value):,.2f}"
    except (TypeError, ValueError):
        return str(value)


async def _load_incident(session: AsyncSession, incident_id: int) -> Incident | None:
    stmt = (
        select(Incident)
        .where(Incident.id == incident_id)
        .options(
            selectinload(Incident.event).selectinload(DisruptionEvent.vessel),
            selectinload(Incident.event).selectinload(DisruptionEvent.affected_parties),
            selectinload(Incident.options),
            selectinload(Incident.participants),
            selectinload(Incident.votes),
            selectinload(Incident.dissents),
            selectinload(Incident.decisions),
        )
    )
    res = await session.execute(stmt)
    return res.scalar_one_or_none()


def _build_record(incident: Incident, generated_at: dt.datetime) -> dict[str, Any]:
    """Assemble the structured (JSON) decision record from the incident graph."""
    event = incident.event
    vessel_name = event.vessel.name if (event and event.vessel) else None

    # Quorum tally: summed confidence per option (the agents' vote).
    score_by_option: dict[int, float] = {}
    for v in incident.votes:
        score_by_option[v.option_id] = score_by_option.get(v.option_id, 0.0) + (v.confidence or 0.0)
    leading_id = max(score_by_option, key=score_by_option.get) if score_by_option else None

    dissent = incident.dissents[-1] if incident.dissents else None
    decision = incident.decisions[-1] if incident.decisions else None

    return {
        "dossier": {
            "incident_id": incident.id,
            "band_room_id": incident.band_room_id,
            "phase": incident.phase,
            "generated_at": generated_at.isoformat(),
        },
        "event": {
            "vessel": vessel_name,
            "mmsi": event.mmsi if event else None,
            "port": event.port if event else None,
            "type": event.type if event else None,
            "severity": event.severity if event else None,
            "detected_at": event.detected_at.isoformat() if (event and event.detected_at) else None,
            "basis": event.basis if event else None,
            "source": event.source if event else None,
        },
        "affected_importers": [
            {
                "importer_name": p.importer_name,
                "cargo_desc": p.cargo_desc,
                "bol_ref": p.bol_ref,
                "inferred": p.inferred,
                "basis": p.basis,
                "source": p.source,
                "source_url": p.source_url,
            }
            for p in (event.affected_parties if event else [])
        ],
        "options": [
            {
                "id": o.id,
                "proposer": o.proposer,
                "type": o.type,
                "feasibility": o.feasibility,
                "eta_delta_hours": o.eta_delta_hours,
                "cost_delta": float(o.cost_delta) if o.cost_delta is not None else None,
                "risk": o.risk,
                "rationale": o.rationale,
                "quorum_vote_score": round(score_by_option.get(o.id, 0.0), 3),
                "is_recommended": o.id == leading_id,
            }
            for o in incident.options
        ],
        "quorum": {
            "leading_option_id": leading_id,
            "scores": {str(k): round(v, 3) for k, v in score_by_option.items()},
            "voters": sorted({v.agent_id for v in incident.votes}),
        },
        "dissent": (
            {
                "target_option_id": dissent.target_option_id,
                "objection": dissent.objection,
                "material": dissent.material,
                "basis": dissent.basis,
            }
            if dissent
            else None
        ),
        "human_decision": (
            {
                "action": decision.human_action,
                "actor": decision.actor,
                "reason": decision.reason,
                "option_id": decision.option_id,
                "decided_at": decision.decided_at.isoformat() if decision.decided_at else None,
            }
            if decision
            else None
        ),
        "participants": [
            {"role": p.role, "framework": p.framework, "status": p.status}
            for p in incident.participants
        ],
        "provenance_note": (
            "Vessel positions: live AIS (aisstream.io). Affected importers: public U.S. "
            "Customs bills of lading (19 CFR §103.31); pre-arrival associations flagged "
            "'inferred'. D&D costs: published Maersk U.S. import demurrage tariff. Agent "
            "rationales are model-generated and labelled as such. No data is fabricated (C1)."
        ),
    }


def _render_html(rec: dict[str, Any]) -> str:
    d = rec["dossier"]
    e = rec["event"]
    dec = rec["human_decision"]
    dis = rec["dissent"]

    decided_badge = ""
    if dec:
        color = "#059669" if str(dec["action"]).lower().startswith("approv") else "#e11d48"
        decided_badge = (
            f'<span style="background:{color};color:#fff;padding:3px 10px;border-radius:6px;'
            f'font-weight:700;text-transform:uppercase;font-size:12px">{_esc(dec["action"])}</span>'
        )

    importer_rows = "".join(
        f"<tr><td>{_esc(p['importer_name'])}</td><td>{_esc(p['cargo_desc'] or 'General Cargo')}</td>"
        f"<td>{'Inferred' if p['inferred'] else 'Fact'}</td>"
        f"<td>{_esc(p['bol_ref'] or '—')}</td>"
        f"<td class='muted'>{_esc(p['basis'])}</td></tr>"
        for p in rec["affected_importers"]
    ) or "<tr><td colspan='5' class='muted'>No affected importers resolved for this voyage.</td></tr>"

    option_rows = "".join(
        f"<tr class='{'rec' if o['is_recommended'] else ''}'>"
        f"<td>{_esc(o['proposer'])}</td><td>{_esc(o['type'])}</td><td>{_esc(o['feasibility'])}</td>"
        f"<td style='text-align:right'>{_esc(o['eta_delta_hours'])} h</td>"
        f"<td style='text-align:right'>{_money(o['cost_delta'])}</td>"
        f"<td style='text-align:right'>{o['quorum_vote_score']:.2f}</td>"
        f"<td>{'★ recommended' if o['is_recommended'] else ''}</td></tr>"
        for o in rec["options"]
    ) or "<tr><td colspan='7' class='muted'>No recovery options recorded.</td></tr>"

    participant_chips = " ".join(
        f"<span class='chip'>{_esc(p['role'])} · {_esc(p['framework'])}</span>"
        for p in rec["participants"]
    )

    dissent_block = (
        f"<div class='card warn'><div class='label'>Recorded Adversarial Dissent "
        f"({'MATERIAL' if dis['material'] else 'non-material'})</div>"
        f"<p>{_esc(dis['objection'])}</p><p class='muted'>Basis: {_esc(dis['basis'])}</p></div>"
        if dis
        else ""
    )

    decision_block = (
        f"<div class='card'><div class='label'>Human Decision Gate {decided_badge}</div>"
        f"<p><b>{_esc(dec['actor'])}</b>: &ldquo;{_esc(dec['reason'])}&rdquo;</p>"
        f"<p class='muted'>Option #{_esc(dec['option_id'])} · {_esc(dec['decided_at'])}</p></div>"
        if dec
        else "<div class='card muted'>No human decision recorded yet.</div>"
    )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Freight-Room Decision Record — Incident #{d['incident_id']}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif; color:#0f172a; margin:0; padding:32px; background:#f8fafc; }}
  .sheet {{ max-width: 900px; margin:0 auto; background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:32px; }}
  h1 {{ font-size:22px; margin:0 0 4px; }}
  h2 {{ font-size:13px; text-transform:uppercase; letter-spacing:.06em; color:#2563eb; margin:24px 0 8px; }}
  .sub {{ color:#64748b; font-size:13px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ text-align:left; padding:7px 8px; border-bottom:1px solid #eef2f7; vertical-align:top; }}
  th {{ color:#64748b; font-size:11px; text-transform:uppercase; letter-spacing:.04em; }}
  tr.rec {{ background:#eff6ff; }}
  .muted {{ color:#94a3b8; }}
  .grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-top:8px; }}
  .stat {{ border:1px solid #eef2f7; border-radius:8px; padding:10px 12px; }}
  .stat .k {{ font-size:10px; text-transform:uppercase; color:#94a3b8; letter-spacing:.04em; }}
  .stat .v {{ font-size:15px; font-weight:700; }}
  .card {{ border:1px solid #e2e8f0; border-radius:8px; padding:12px 14px; margin-top:8px; }}
  .card.warn {{ border-color:#fecdd3; background:#fff1f2; }}
  .label {{ font-size:11px; text-transform:uppercase; letter-spacing:.05em; color:#64748b; margin-bottom:6px; }}
  .chip {{ display:inline-block; background:#f1f5f9; border:1px solid #e2e8f0; border-radius:6px; padding:3px 8px; font-size:11px; margin:2px; }}
  footer {{ margin-top:24px; padding-top:12px; border-top:1px solid #eef2f7; color:#94a3b8; font-size:11px; }}
  @media print {{ body {{ background:#fff; padding:0; }} .sheet {{ border:none; }} }}
</style></head>
<body><div class="sheet">
  <h1>Freight-Room — Disruption Decision Record</h1>
  <div class="sub">Incident #{d['incident_id']} · Band room {_esc(d['band_room_id'])} · phase <b>{_esc(d['phase'])}</b> · generated {_esc(d['generated_at'])}</div>

  <h2>Disruption</h2>
  <div class="grid">
    <div class="stat"><div class="k">Vessel</div><div class="v">{_esc(e['vessel'] or '—')}</div></div>
    <div class="stat"><div class="k">Port</div><div class="v">{_esc(e['port'] or '—')}</div></div>
    <div class="stat"><div class="k">Type</div><div class="v">{_esc(e['type'] or '—')}</div></div>
    <div class="stat"><div class="k">Severity</div><div class="v">{_esc(e['severity'] or '—')}</div></div>
  </div>
  <p class="muted" style="margin-top:8px">Detected {_esc(e['detected_at'])} · {_esc(e['basis'])} · source: {_esc(e['source'])}</p>

  <h2>Affected importers (bill-of-lading provenance)</h2>
  <table><thead><tr><th>Importer</th><th>Cargo</th><th>Provenance</th><th>BoL</th><th>Basis</th></tr></thead>
  <tbody>{importer_rows}</tbody></table>

  <h2>Recovery options &amp; quorum vote</h2>
  <table><thead><tr><th>Proposer</th><th>Strategy</th><th>Feasibility</th><th style="text-align:right">ETA Δ</th><th style="text-align:right">D&amp;D cost Δ</th><th style="text-align:right">Quorum score</th><th></th></tr></thead>
  <tbody>{option_rows}</tbody></table>

  {dissent_block}

  <h2>Decision</h2>
  {decision_block}

  <h2>Collaborating agents (via Band)</h2>
  <div>{participant_chips}</div>

  <footer>{_esc(rec['provenance_note'])}</footer>
</div></body></html>"""


async def build_dossier(session: AsyncSession, incident_id: int) -> dict[str, Any] | None:
    """Generate (and persist) the dossier for an incident.

    Returns {"html", "record", "html_path", "json_path"} or None if not found.
    """
    incident = await _load_incident(session, incident_id)
    if incident is None:
        return None

    generated_at = utcnow()
    record = _build_record(incident, generated_at)
    html_doc = _render_html(record)

    DOSSIER_DIR.mkdir(parents=True, exist_ok=True)
    html_path = DOSSIER_DIR / f"incident_{incident_id}.html"
    json_path = DOSSIER_DIR / f"incident_{incident_id}.json"
    html_path.write_text(html_doc, encoding="utf-8")
    json_path.write_text(json.dumps(record, indent=2), encoding="utf-8")

    session.add(
        Dossier(
            room_id=incident.id,
            pdf_uri=str(html_path),  # HTML doc (print-to-PDF); no heavy PDF dep
            json_uri=str(json_path),
            source="db_room_record",
        )
    )
    await session.commit()

    return {
        "html": html_doc,
        "record": record,
        "html_path": str(html_path),
        "json_path": str(json_path),
    }
