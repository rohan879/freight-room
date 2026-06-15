# Secrets Hygiene

**NEVER COMMIT REAL KEYS TO THIS REPO.**

## Where to find real keys?
Real keys are stored in [Insert Private Location: e.g., Pinned Discord Thread / 1Password].

## How to use locally?
1. Copy `infra/.env.example` to the root `.env`.
2. Get the values from the private store and fill them in.

## Shared Infrastructure
- **Neon (Postgres):** `DATABASE_URL` is shared for dev. Don't run local migrations without coordination.
- **Upstash (Redis):** `REDIS_URL` is shared.

## Teammate Key Responsibilities
- **Manush:** AISSTREAM_API_KEY
- **Dhruv:** BAND_API_KEY
- **Vraj:** Database schema/migrations
- **Chaitanya:** AIMLAPI/Featherless keys
