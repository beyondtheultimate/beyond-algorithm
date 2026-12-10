# Beyond Algorithm backend

FastAPI service for the existing vanilla frontend. It stores accounts, classrooms, memberships, announcements, lab content, assignments/quizzes, timed sittings, server-graded submissions, feedback, experiments and progress in SQLite through SQLAlchemy. The four lab simulations remain frontend owned. Correct answers and explanations for the built-in checks are seeded in the database and omitted from all question delivery responses.

## Architecture note

No architecture document was present in the checked repository. The parent README describes only a frontend demo. This implementation follows the requested technology and feature list and the routes and product concepts visible in that frontend. If the canonical architecture exists elsewhere in this conversation or a separate file, compare its exact contracts and adapt before wiring the frontend.

## Setup

PowerShell from this directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `JWT_SECRET` in `.env` to a long random value before accepting logins. Do not commit `.env`. SQLite is the default. Migrations are required before start; the service startup seeds the four built-in lab records and protected knowledge checks.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Health check: `GET http://127.0.0.1:8000/health`. Interactive OpenAPI docs are at `/docs`.

Password reset requests are enumeration-safe. To deliver reset tokens, configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM`; without SMTP, requests are accepted but no delivery occurs. Gemini is disabled until `GEMINI_API_KEY` is configured. Its key is read only by the backend. `GEMINI_MODEL` selects the server-side model.

## Tests

Tests create and remove a temporary SQLite database; no production/default DB is touched.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## API

All application routes use `/api/v1`. Bearer access tokens are short lived; `/auth/refresh` rotates a single-use refresh token. Roles are checked on the server.

| Area | Routes |
|---|---|
| Health | `GET /health` |
| Auth | `POST /auth/signup`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/password-reset/request`, `/auth/password-reset/complete`; `GET /auth/me` |
| Labs | `GET /labs`, `GET /labs/{lab_id}/quiz`; `POST /labs/{lab_id}/sittings` |
| Classrooms | `POST /classrooms`, `GET /classrooms`, `POST /classrooms/join`, `DELETE /classrooms/{id}/members/me`, `GET /classrooms/{id}/members` |
| Announcements | `GET` and `POST /classrooms/{id}/announcements` |
| Items | `POST /items`, `GET /items`, `PATCH /items/{id}/publish` |
| Quiz sittings | `POST /items/{id}/sittings`, `POST /sittings/{id}/submit`, `GET /sittings`, `PATCH /sittings/{id}/feedback` |
| Student learning | `POST /experiments`, `GET /progress` |
| Teacher reports | `GET /classrooms/{id}/analytics`, `GET /classrooms/{id}/submissions` |
| Assistant | `POST /assistant/chat` |

Question kinds supported: `single_choice`, `multi_choice`, and `short_answer`. Choice answer indices are validated at authoring and submission. Short answers are graded case-insensitively against the teacher's expected answer. Assignments accept a text response and are left for teacher feedback instead of auto-scoring. Quiz duration is selected by the teacher and enforced by the server. Never send answer keys as part of the client request when reading a quiz; answer keys are only accepted by teacher item creation and remain private in storage.

## Migration and transaction details

Current Alembic revision: `0001_initial`. Active sittings have a SQLite/PostgreSQL partial unique index on `(student_id, item_key)` where status is `active`, in addition to transactional locking/retry handling. All stored timestamps use UTC; naive incoming deadlines are interpreted as UTC.

## Limitations

The supplied checkout had no canonical architecture contract to compare against, and the frontend is intentionally not integrated in this phase. Email reset delivery requires SMTP configuration. Gemini requests require an API key and network reachability; failures return `502` and missing configuration returns `503`. Automatic short-answer grading is exact normalized text matching; teacher feedback remains available for submissions.
