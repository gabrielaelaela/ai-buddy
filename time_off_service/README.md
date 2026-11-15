# Time Off Service (US-03, MVP)

Standalone REST API for **one-day** time-off requests. Python 3.12, FastAPI,
SQLAlchemy async, PostgreSQL 17 — same backend stack as AI Buddy.

## Run with AI Buddy

From the repository root, ensure `.env` has the existing `POSTGRES_USER` and
`POSTGRES_PASSWORD` values, then run:

```bash
docker compose up --build time_off_service
```

- API: http://localhost:8001
- Swagger UI: http://localhost:8001/docs
- PostgreSQL: `localhost:5434` by default (`time_off` database), separate from
  AI Buddy's database on port 5433 (or whatever `POSTGRES_PORT` is set to).

The service creates its two tables automatically at startup (**no Alembic**).
It seeds `users` from its own `data/seed/users.json`, copied **unchanged** from
`server/data/seed/users.json`. Only `user_id`, `buddy_id` and `lead_id` are stored locally.
The seed is idempotent on restart and doesn't erase existing requests. **There
is no live synchronization with AI Buddy.** Changes to the original seed must
be copied to this service's JSON explicitly.

## Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/time-off/requests` | Create a one-day request |
| `PATCH` | `/api/time-off/requests/{id}/decision` | Approve/reject by manager |
| `POST` | `/api/time-off/requests/{id}/cancel` | Cancel by author |
| `GET` | `/api/time-off/requests/{id}` | Get request and status |
| `GET` | `/api/time-off/requests?user_id=1` | List employee requests |
| `GET` | `/api/time-off/requests?manager_id=3` | List manager requests |
| `GET` | `/api/time-off/requests?reviewer_id=2` | List assigned trainees’ requests (read-only for the buddy) |

### Examples

```bash
curl -X POST http://localhost:8001/api/time-off/requests \
  -H 'Content-Type: application/json' \
  -d '{"user_id":1,"date":"2026-12-10"}'

curl -X PATCH http://localhost:8001/api/time-off/requests/1/decision \
  -H 'Content-Type: application/json' \
  -d '{"manager_id":3,"decision":"approved"}'

curl -X POST http://localhost:8001/api/time-off/requests/1/cancel \
  -H 'Content-Type: application/json' \
  -d '{"user_id":1}'

curl http://localhost:8001/api/time-off/requests/1
```

A created request starts in `pending`. Its `manager_id` is copied from the
employee's `lead_id` at creation.
Only the team lead stored in the request `manager_id` can change `pending` to `approved` or `rejected`. An assigned buddy can list and view the request, but cannot make a decision.
Use `GET /api/time-off/requests?reviewer_id=<user_id>` to list requests for
employees linked as the caller's buddy or lead; the curator dashboard uses this
for read-only visibility. The author can cancel `pending` or `approved`; rejected
and cancelled requests are final. Responses include `request_url`, a relative
API link for checking status. Past dates and duplicate active requests for the
same user/day are rejected. A missing team lead is an error (409).

**MVP security limitation:** The request bodies supply employee/manager IDs.
Without authentication these IDs can be impersonated. Do not expose this API
to untrusted networks or treat its authorization checks as real identity
verification. Authentication must be added before production use.

## Tests

```bash
cd time_off_service
pip install -r requirements-dev.txt
pytest -q
```

Tests run against an in-memory SQLite database; production uses PostgreSQL.
