# Freight-Room — lablab Submission Package
**Band of Agents Hackathon · final submission copy + video script**

> Fill the `[brackets]` from the dress rehearsal (real numbers from the demo run). Everything here is ready to paste into the lablab submission form.

---

## Project title
**Freight-Room — Cross-Company Supply-Chain Disruption War Room**

## Short description (one line)
A multi-agent war room where AI agents from different frameworks discover each other in a Band room, negotiate a recovery plan for a real shipping disruption with real demurrage costs, and hand one recommendation to a human — with a full audit trail.

## Long description
Ocean carriers billed **$15.4B in demurrage & detention (2020–2025)**, and when a vessel is delayed the response is scattered across companies, tools, and inboxes. Freight-Room makes that coordination an agent-driven, auditable workflow — with **Band as the load-bearing coordination layer**.

A **Sentinel** agent watches a **live AIS** feed; when a real vessel dwells at anchor or its ETA slips, it **opens a Band room and recruits — at runtime — only the agents the incident needs**. It pulls the **real importers** whose cargo is affected from **public U.S. Customs bills of lading**. Then seven agents across **three frameworks** (LangGraph, PydanticAI, CrewAI) collaborate through Band via @mention handoffs: **Logistics** proposes recovery options, **Finance** prices each in **real demurrage cost** from the published Maersk tariff, **Carrier** counters with tariff/FMC-grounded terms, **Procurement** finds alternate supply, **Customer-Impact** assesses SLA fallout, and an adversarial **Dissent** agent attacks the leading option. A **quorum vote** produces a single recommendation with **recorded dissent**, which a human **Ops Manager approves or rejects** in a live dashboard — the decision flows back into the Band room, and a one-page **audit dossier** is generated from the full record.

Band is used as the actual collaboration layer — runtime discovery/recruitment, @mention task handoffs, shared structured context, task-state, and the room history as the audit source — not a wrapper or notifier. Partner tech is load-bearing: **AI/ML API** powers a per-agent-role model router (a different frontier model per role through one endpoint), and **Featherless** runs the specialist open-source event-severity classifier. Every input is live or real public data — no fabricated vessels, importers, or rates.

## Technology & category tags
`multi-agent` · `band` · `langgraph` · `pydantic-ai` · `crewai` · `ai-ml-api` · `featherless` · `supply-chain` · `logistics` · `fastapi` · `nextjs` · `real-time` · `human-in-the-loop` · `audit-trail`

## Links
- Public repo: https://github.com/rohan879/freight-room
- Live demo (landing): https://freight-room.vercel.app
- Live console (war room): https://freight-room.vercel.app/console
- Backend: https://freight-room-backend.up.railway.app

---

## 3-minute video script (shot by shot)

**0:00–0:25 — The problem (talking head + a stat card)**
> "Carriers billed **$15.4 billion** in demurrage and detention in five years. When a ship is late, logistics, finance, procurement, the carrier, and customer teams — across different companies — scramble over email while the cost clock ticks. We built Freight-Room: a war room where their AI agents do the coordinating, through Band."

**0:25–0:45 — Trigger on real data (screen: dashboard map)**
> "This is live AIS. Our detector flags a real disruption — [VESSEL] at anchor at [PORT] for [N] minutes." → show the red pulsing vessel + the **D&D cost-of-inaction meter** ticking up.

**0:45–1:25 — Band room forms + recruitment (screen: room feed)**
> "A Sentinel agent opens a **Band room** and **recruits the right agents at runtime** — Logistics, Carrier, Finance, Procurement, Customer-Impact." → show `agent_recruited` cards joining, each labelled with its **framework** (LangGraph / PydanticAI / CrewAI). "And it names the **real importers** whose cargo is on that ship — pulled from public U.S. customs bills of lading." → show Affected Importers panel ([IMPORTER], `inferred`).

**1:25–2:05 — Negotiation with real costs (screen: feed + options table)**
> "The agents negotiate through Band — every handoff is an @mention." → show @mention handoff highlighted. "Logistics proposes options; Finance prices each in **real demurrage cost** from the Maersk tariff." → options table fills with **$ cost deltas** + tariff source links.

**2:05–2:35 — Quorum, dissent, human gate (screen: approval panel)**
> "The agents **vote**. An adversarial **Dissent** agent attacks the leading option — recorded, not hidden." → show recommendation with **quorum vote score** + the CONTESTED dissent badge. "Then a human approves." → click **Approve**; show the decision post back into the room + phase flip to Approved.

**2:35–3:00 — Audit dossier + close (screen: dossier)**
> "And the whole thing becomes a one-page **audit dossier** — every option, cost, vote, the dissent, and the human decision, with provenance." → open the dossier. "Seven agents, three frameworks, one Band room, real data, human-approved. That's Freight-Room."

## Slide outline (5 slides)
1. **Title** — Freight-Room + one-liner + the live demo URL.
2. **Problem** — $15.4B D&D; cross-company coordination is manual; the cost clock.
3. **Architecture** — the mermaid diagram (Band at the center; AIS → Sentinel → room → agents → dashboard → human → dossier). Call out: *Band = coordination layer, not a wrapper.*
4. **Agent cast** — the 7-agent / 3-framework table + per-role models (AI/ML API) + Featherless classifier.
5. **Why it wins** — runtime discovery/recruitment, real data (no fakes), quorum + recorded dissent, human gate, audit dossier; mapped to the 4 judging criteria + both partner prizes.

## Cover image (brief)
Dark war-room dashboard screenshot: the map with the red disrupted vessel + anchorage polygon on the left, the structured Band room feed with @mention handoffs on the right, the D&D dollar-meter prominent. Overlay the title "Freight-Room" + "7 agents · 3 frameworks · 1 Band room."
