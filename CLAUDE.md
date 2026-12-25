# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Backend (Django + DRF) for OilaOS, a family app with an Uzbek UI: medicines, money, family roles. This repo owns the backend and its API documentation only; web and mobile clients are built by others from those docs.

The design lives in the team's Figma file (the `Arxitektura` page lists all planned screens); ask for the link, and keep it out of this public repo. Implemented so far: OTP auth, family/roles/invites, medicines with dose logging, manual income/expense, medicine reminders with push, pharmacy onboarding with price-list import and price search, catalog-linked medicines with refill offers, box code scan and expiry notices, reservations with branch trust, demand report, price sync API. Not yet: snooze, delivery and payment (waiting for the law), utilities, debts, savings, medical archive, calendar, subscription.

## Commands

```bash
uv sync
cp .env.example .env                  # DEBUG=true; SQLite unless DATABASE_URL is set
uv run python manage.py migrate
uv run python manage.py runserver     # Swagger UI at /api/docs/ (DEBUG only)
uv run python manage.py run_scheduler # reminders and push; separate process (--once for one tick)
uv run python manage.py import_products catalog.csv  # medicine catalog; columns in --help

uv run pytest
uv run pytest tests/test_auth_and_family.py::test_resend_cooldown
uv run ruff check . && uv run ruff format .
```

In development OTP codes and pushes are printed to the log.

## Architecture

- One app per domain (`accounts`, `families`, `medications`, `finance`, `notifications`, `catalog`, `pharmacies`, `reservations`); `core/errors.py` defines the single error shape and `APIError`. Business rules live in each app's `services.py`, views stay thin.
- **Tenancy**: a user belongs to at most one family through `Member`. Every family-scoped view resolves `families.access.current_member` and filters by `member.family`; ids sent by clients are checked with `family_member_or_400`. Objects outside the caller's visibility return 404.
- **Roles**: `admin` manages the family; `admin`/`adult` (`Member.is_manager`) see all medicines and money; `elder` sees only their own; `child` has own medicines but no finance.
- A `Member` may have no account. Removing one deactivates the row and detaches the user so history survives.
- Double-dose protection is a database unique constraint on `(medication, date, time)`; offline retries of transactions are deduplicated by `client_id`.
- `Notification` rows are both the in-app list and the push outbox. The scheduler is idempotent through `dedupe_key`; it needs no Celery or Redis. `notifications.services.process(now=...)` takes the clock as an argument for tests.
- **Pharmacy tenancy** is separate from families: `pharmacies.access.current_staff` and filtering by `staff.organization`. Pharmacy endpoints must never expose family data. Only approved, licensed organizations are public; editing reviewed fields returns one to `pending`.
- **Price import is two steps** (check, then apply). Rows match exactly (barcode, pharmacy code, alias, full label) — never by similarity, because 5 mg and 50 mg must not meet. A file is a full price list: offers it omits go out of stock. `catalog.text.search_key` (Latin/Cyrillic folding) is for search and suggestions only; matching stays on `normalize`. Changing its rules needs a migration that rebuilds `Product.search_text`.
- **`reservations` is the only place families and pharmacies meet.** Pharmacy-side serializers list fields one by one and carry no family, member or phone; demand figures hide groups under 10. Reserving must not be launched before the legal opinion on health data.
- Request bodies are JSON except the import upload. DRF reads an omitted boolean in form data as `False`, so give booleans that default to true an explicit `default`.
- Money is whole so'm (integer). Time zone is `Asia/Tashkent`. URLs have no trailing slash, under `/api/v1/`.

## API documentation (`api-docs` branch)

Client developers read only the `api-docs` branch: an orphan branch with no code (per-module Markdown, `openapi.yaml`, `CHANGELOG.md`). Any change to a request, response, error code or permission must be published there in the same piece of work:

```bash
git worktree add ../oilaos-api-docs api-docs
DEBUG=true uv run python manage.py spectacular --validate --fail-on-warn --file ../oilaos-api-docs/openapi.yaml
# update the module .md files and CHANGELOG.md, then commit and push from that worktree
git worktree remove ../oilaos-api-docs
```
