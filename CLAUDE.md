# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Backend (Django + DRF) for OilaOS, a family app with an Uzbek UI: medicines, money, family roles. This repo owns the backend and its API documentation only; web and mobile clients are built by others from those docs.

The design lives in the team's Figma file (the `Arxitektura` page lists all planned screens); ask for the link, and keep it out of this public repo. Implemented so far: OTP auth, family/roles/invites, medicines with dose logging, manual income/expense. Not yet: push/reminders, utilities, debts, savings, pharmacy, medical archive, calendar, subscription.

## Commands

```bash
uv sync
cp .env.example .env                  # DEBUG=true; SQLite unless DATABASE_URL is set
uv run python manage.py migrate
uv run python manage.py runserver     # Swagger UI at /api/docs/ (DEBUG only)

uv run pytest
uv run pytest tests/test_auth_and_family.py::test_resend_cooldown
uv run ruff check . && uv run ruff format .
```

In development OTP codes are printed to the server log.

## Architecture

- One app per domain (`accounts`, `families`, `medications`, `finance`); `core/errors.py` defines the single error shape and `APIError`. Business rules live in each app's `services.py`, views stay thin.
- **Tenancy**: a user belongs to at most one family through `Member`. Every family-scoped view resolves `families.access.current_member` and filters by `member.family`; ids sent by clients are checked with `family_member_or_400`. Objects outside the caller's visibility return 404.
- **Roles**: `admin` manages the family; `admin`/`adult` (`Member.is_manager`) see all medicines and money; `elder` sees only their own; `child` has own medicines but no finance.
- A `Member` may have no account. Removing one deactivates the row and detaches the user so history survives.
- Double-dose protection is a database unique constraint on `(medication, date, time)`; offline retries of transactions are deduplicated by `client_id`.
- Money is whole so'm (integer). Time zone is `Asia/Tashkent`. URLs have no trailing slash, under `/api/v1/`.

## API documentation (`api-docs` branch)

Client developers read only the `api-docs` branch: an orphan branch with no code (per-module Markdown, `openapi.yaml`, `CHANGELOG.md`). Any change to a request, response, error code or permission must be published there in the same piece of work:

```bash
git worktree add ../oilaos-api-docs api-docs
DEBUG=true uv run python manage.py spectacular --validate --fail-on-warn --file ../oilaos-api-docs/openapi.yaml
# update the module .md files and CHANGELOG.md, then commit and push from that worktree
git worktree remove ../oilaos-api-docs
```
