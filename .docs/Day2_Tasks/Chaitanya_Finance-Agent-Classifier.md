# Day 2 — Chaitanya · Finance Agent + Classifier Wiring
**Freight-Room · Tuesday, June 16, 2026**

> You own both partner integrations (`backend/classifier.py`, `agents/band_lib/model_router.py`, `Model_Map.md`). Today you keep them **load-bearing on the live path**: a **Finance agent** that puts a **real demurrage/detention dollar figure** on every option (the number judges remember), and the **Featherless classifier** wired into Kelin's detector so `DisruptionEvent.severity` is a real model output, not a constant.

## Objective
1. **Finance agent** (`agents/finance/main.py`) — annotates each option with real D&D `cost_delta` using Vraj's tariff helper.
2. **Wire `classify_event()`** into the detection path (real Featherless severity).
3. Keep the **partner-prize narrative** true to what's running (update `Model_Map.md` if models change).

## Prereqs
- `model_router.client_for("finance")` → (`mistral-nemo` via AI/ML API). `classifier.classify_event()`.
- Dhruv's `registry.py` + `protocol.py`; Vraj's `compute_dd_exposure()` cost helper + loaded `tariff_rates`.
- Day-1 finding: wake on @mention; reply by @mentioning the next role.

## Tasks

### 1. Finance agent (`agents/finance/main.py`)
- Scaffold from `carrier_spike/main.py` (simple loop) but back it with `model_router.client_for("finance")` (raw OpenAI-compatible client) — you mostly do structured arithmetic + a short rationale, so a light model is fine.
- `on_message`: when @mentioned by Logistics with option(s):
  - For each option, compute **real D&D exposure** via Vraj's `compute_dd_exposure(carrier, port, equipment, days)` (uses real `tariff_rates`), plus the **"do nothing" baseline** dollar-meter ($/day × expected dwell). Set `cost_delta`.
  - Post the **cost-annotated options** back through `protocol.format_message(...)`, @mentioning the Sentinel (and Carrier if a dispute is relevant). Persist updated `options.cost_delta`.
- Every figure must cite a real tariff source (Vraj's helper returns `source_url`); **no invented numbers** (C1).

### 2. Wire the Featherless classifier into detection
- Coordinate with Kelin: `detector.py` calls `classify_event({vessel, port, dwell_minutes, eta_slip_hours, vessel_type})` → `severity` for the `DisruptionEvent`.
- Confirm the **real Featherless call** works end-to-end (key set, `Qwen2.5-1.5B-Instruct`, base URL). The rule-based `get_mock_response()` is a **resilience fallback only** — make sure the live path hits the real model during the demo, and log which path ran so we don't accidentally present mock output as real.
- Sanity-check severity outputs on a couple of real events (does a long dwell score higher?).

### 3. Partner-prize integrity
- If any model id changed (AI/ML API availability), update `model_router.ROLE_MODELS` + `.docs/Model_Map.md` so the narrative matches reality. Note real per-call latency so a slow model doesn't stall the room (Finance is on the critical handoff path).

## Definition of Done
- [ ] Finance agent online → annotates each option with a **real D&D `cost_delta`** (cited tariff) and @mentions back.
- [ ] `cost_delta` persisted on `options`; baseline dollar-meter value available for the dashboard.
- [ ] `classify_event()` runs on the **real Featherless model** in the live detection path (mock only on failure, and logged).
- [ ] `Model_Map.md` matches the models actually running.

## Dependencies
- **Needs:** `compute_dd_exposure()` + loaded tariffs (Vraj); options to cost (Varun); `registry.py`/`protocol.py` (Dhruv); detector hook (Kelin).
- **Provides:** the real cost numbers (the demo's "wow" figure) + real severity → both partner integrations stay load-bearing.

## Gate contribution
Co-owns gate items 3 & 4 (a cross-framework agent posting structured, **real-cost** options; both partner techs on the live path).
