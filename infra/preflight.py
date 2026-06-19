"""Pre-dress-rehearsal readiness check.

Verifies everything the full 7-agent run needs BEFORE you launch `make run-all`,
so config gaps surface in seconds instead of as confusing runtime failures:

  - Neon Postgres reachable
  - Upstash Redis reachable
  - all 7 agent roles resolve to a DISTINCT Band agent under ONE account
    (same-account = instant recruitment; a duplicate id means two agent
    processes would share one Band identity and collide)
  - partner / data keys present (optionally probed with a 1-token call)

Read-only. Never prints API keys.

Run:  cd backend && uv run python ../infra/preflight.py [--probe-models]
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "agents"))

import registry  # noqa: E402  (standalone: only os + httpx)

ROLES = ["sentinel", "logistics", "carrier", "finance", "procurement", "customer_impact", "dissent"]
REST_URL = os.getenv("THENVOI_REST_URL", "https://app.band.ai/").rstrip("/")

OK, WARN, BAD = "[ OK ]", "[WARN]", "[FAIL]"


def short(value: str | None) -> str:
    return (value[:8] + "...") if value else "-"


async def check_neon() -> bool:
    try:
        from sqlalchemy import text
        from database import engine  # config-normalized URL (handles Neon ssl)
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        print(f"{OK} Neon Postgres: connected")
        return True
    except Exception as e:
        print(f"{BAD} Neon Postgres: {e}")
        return False


async def check_redis() -> bool:
    try:
        from redis_client import get_redis_client
        r = get_redis_client()
        await r.ping()
        await r.aclose()
        print(f"{OK} Upstash Redis: connected")
        return True
    except Exception as e:
        print(f"{BAD} Upstash Redis: {e}")
        return False


async def check_agents() -> bool:
    print("\nBand agents (one distinct agent per role, same account):")
    resolved: dict[str, dict] = {}
    for role in ROLES:
        try:
            resolved[role] = registry.participant(role)
        except Exception as e:
            resolved[role] = {"id": None, "handle": None, "api_key": None, "error": str(e)}

    # id -> [roles] to detect duplicates (registry reuse-fallbacks)
    id_to_roles: dict[str, list[str]] = {}
    for role, p in resolved.items():
        if p.get("id"):
            id_to_roles.setdefault(p["id"], []).append(role)

    owners: set[str] = set()
    all_good = True
    async with httpx.AsyncClient(timeout=10.0) as client:
        for role in ROLES:
            p = resolved[role]
            aid, key = p.get("id"), p.get("api_key")
            dupes = [r for r in id_to_roles.get(aid, []) if r != role] if aid else []
            if not aid or not key:
                print(f"  {BAD} {role:<16} no credentials resolved")
                all_good = False
                continue
            # Verify the key works + capture the owner account
            try:
                resp = await client.get(f"{REST_URL}/api/v1/agent/me", headers={"X-API-Key": key})
                if resp.status_code != 200:
                    print(f"  {BAD} {role:<16} /agent/me -> HTTP {resp.status_code}")
                    all_good = False
                    continue
                data = resp.json().get("data", {})
                owner = data.get("owner_uuid")
                if owner:
                    owners.add(owner)
                handle = data.get("handle") or p.get("handle")
                if dupes:
                    print(f"  {BAD} {role:<16} id {short(aid)} handle={handle}  "
                          f"DUPLICATE of: {', '.join(dupes)} (register a distinct agent)")
                    all_good = False
                else:
                    print(f"  {OK} {role:<16} id {short(aid)} handle={handle}")
            except Exception as e:
                print(f"  {BAD} {role:<16} {e}")
                all_good = False

    if len(owners) > 1:
        print(f"  {WARN} agents span {len(owners)} Band accounts — recruitment will NOT be "
              f"instant/active across accounts. Register all under ONE account.")
        all_good = False
    elif len(owners) == 1:
        print(f"  {OK} all agents under a single Band account ({short(next(iter(owners)))})")
    return all_good


def check_keys(probe: bool) -> bool:
    print("\nData / partner keys:")
    required = {
        "AISSTREAM_API_KEY": "live AIS",
        "AIMLAPI_KEY": "AI/ML API (per-role models)",
        "FEATHERLESS_KEY": "Featherless (classifier)",
    }
    ok = True
    for var, label in required.items():
        if os.getenv(var):
            print(f"  {OK} {var:<20} present  ({label})")
        else:
            print(f"  {BAD} {var:<20} MISSING  ({label})")
            ok = False
    if probe and os.getenv("AIMLAPI_KEY"):
        ok = _probe_openai_compatible(
            "AI/ML API", os.getenv("AIMLAPI_KEY"),
            os.getenv("AIMLAPI_BASE_URL", "https://api.aimlapi.com/v1"), "gpt-4o",
        ) and ok
    if probe and os.getenv("FEATHERLESS_KEY"):
        ok = _probe_openai_compatible(
            "Featherless", os.getenv("FEATHERLESS_KEY"),
            os.getenv("FEATHERLESS_BASE_URL", "https://api.featherless.ai/v1"),
            os.getenv("FEATHERLESS_MODEL", "Qwen/Qwen2.5-1.5B-Instruct"),
        ) and ok
    return ok


def _probe_openai_compatible(label: str, key: str, base_url: str, model: str) -> bool:
    try:
        from openai import OpenAI
        client = OpenAI(api_key=key, base_url=base_url)
        client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": "ping"}], max_tokens=1
        )
        print(f"  {OK} {label} live ({model})")
        return True
    except Exception as e:
        print(f"  {WARN} {label} probe failed ({model}): {str(e)[:120]}")
        return False


async def main() -> None:
    parser = argparse.ArgumentParser(description="Freight-Room dress-rehearsal preflight check.")
    parser.add_argument("--probe-models", action="store_true",
                        help="Make a 1-token call to AI/ML API + Featherless to verify the keys work.")
    args = parser.parse_args()

    print("=" * 60)
    print("FREIGHT-ROOM PREFLIGHT")
    print("=" * 60)
    neon = await check_neon()
    redis = await check_redis()
    agents = await check_agents()
    keys = check_keys(args.probe_models)

    print("\n" + "=" * 60)
    if neon and redis and agents and keys:
        print(f"{OK} ALL CHECKS PASSED — clear to run `make run-all`.")
        sys.exit(0)
    print(f"{BAD} Not ready. Fix the items marked [FAIL] above, then re-run.")
    sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
