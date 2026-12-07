# Concert Town

[![CI](https://github.com/MateuszRuszczynski/concert-town-app/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MateuszRuszczynski/concert-town-app/actions/workflows/ci.yml)

A platform for discovering, organizing and attending events: a Django REST API with
a React frontend, deployed to AWS.

## Live demo

[Application](https://mateuszruszczynski.github.io/concert-town-app/) ·
[API docs (Swagger)](https://concert-town.duckdns.org/api/docs/) ·
[Health check](https://concert-town.duckdns.org/health/ready/)

![Event list with search, filtering and sorting](docs/images/events-list.png)

| Role      | E-mail                            | Password          |
| --------- | --------------------------------- | ----------------- |
| Customer  | `customer@demo.concert-town.local`  | `concerttown-demo` |
| Organizer | `organizer@demo.concert-town.local` | `concerttown-demo` |

Demo data is reset every day at 03:00 UTC. Demo accounts cannot upload files and do
not see other visitors' personal data. E-mails are delivered only to verified
addresses (Amazon SES sandbox).

<details>
<summary>Registration confirmation e-mail sent from production</summary>

<img src="docs/images/confirmation-email.png" alt="Registration confirmation e-mail from Concert Town" width="500">

</details>

## Features

- **Customers** browse, search and filter events, register and cancel.
- **Organizers** create and manage their events and see who is attending.
- **Admins** approve requests for the organizer role.
- Confirmation and reminder e-mails sent in the background.

## Architecture

```mermaid
flowchart LR
    user([Browser]) --> pages[GitHub Pages<br/>React]
    user -->|HTTPS| caddy

    subgraph ec2[EC2, Docker Compose]
        caddy[Caddy] --> web[Gunicorn<br/>Django REST]
        web --> redis[(Redis)]
        redis --> worker[Celery worker + beat]
    end

    web --> rds[(RDS PostgreSQL)]
    web --> s3[(S3 images)]
    worker --> rds
    worker --> ses[Amazon SES]

    gha[GitHub Actions] -->|image| ecr[(ECR)]
    gha -->|SSM command| ec2
    ecr --> ec2
```

**Backend:** Python 3.12, Django 6, Django REST Framework, Simple JWT, PostgreSQL 15,
Redis, Celery
**Frontend:** React 19, TypeScript, Vite, TanStack Query, Sass
**Infrastructure:** Docker, GitHub Actions, AWS (EC2, RDS, S3, ECR, SES, SSM, IAM)

## Engineering decisions

- **No overbooking.** Booking, cancellation and capacity changes (API and admin) lock
  the event row. Database constraints back this up, and concurrency tests race many
  users for a few seats.
- **Stored seat counter.** `available_seats` keeps event lists cheap to read, at the
  cost of updating it on every write path.
- **E-mails after commit.** Tasks are queued with `transaction.on_commit`, so a rolled
  back booking sends nothing. Failed deliveries are retried with backoff.
- **Cached event list.** Any change to an event, category or registration bumps a
  cache version.
- **Revocable JWT.** Logout blacklists the access token too, which costs one query per
  authenticated request.
- **No stored AWS keys.** GitHub Actions uses OIDC and the server uses an IAM role.
- **Observability.** JSON logs with request IDs (carried into Celery tasks), liveness
  and readiness endpoints, optional Sentry.

## Run it locally

Requirements: Git, Docker with Compose, Node.js 22.

```bash
git clone https://github.com/MateuszRuszczynski/concert-town-app.git
cd concert-town-app/backend
cp .env.example .env
```

Set `SECRET_KEY` in `.env` (for example `openssl rand -base64 48`) and, to be able to
log in to the demo accounts, `DEMO_PASSWORD`. Then:

```bash
docker compose up --build -d
docker compose exec web python manage.py seed_data
```

In `frontend/`:

```bash
cp .env.example .env.local
npm ci
npm run dev
```

The app runs at `http://localhost:5173/concert-town-app/` and the API docs at
`http://localhost:8000/api/docs/`. All backend settings are listed in
[`backend/.env.example`](backend/.env.example).

## API

The full reference is in Swagger. The essentials:

| Area     | Endpoints                                                                   |
| -------- | --------------------------------------------------------------------------- |
| Auth     | `/api/auth/` `register`, `login`, `token/refresh`, `logout`, `profile`, `organizer-requests` |
| Events   | `/api/events/`, `/api/events/{id}/`, `/api/events/my/`, `/api/events/categories/` |
| Bookings | `/api/bookings/` `register/`, `my-registrations/`, `cancel/{id}/`           |

- **Event list parameters:** `search`, `category=<slug>`, `organizer=<id>`,
  `upcoming=true|false`, `ordering=starts_at|title|price|created_at`, `page`.
- **Booking errors** return `{"detail": "..."}`: `409` when the event is full or you
  are already registered, `400` when booking or cancelling is not allowed.
- **Deleting an event** deactivates it and keeps its registrations.
- **Rate limits:** login 20/min and registration 5/hour per IP, booking 10/hour and
  organizer requests 3/day per user.

## Tests and quality

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
docker compose up -d db
POSTGRES_HOST=localhost coverage run manage.py test && coverage report
ruff check . && ruff format --check .
```

Frontend: `npm run lint` and `npm test -- --run` in `frontend/`.

CI runs linting, a missing-migrations check, backend tests on PostgreSQL and Redis
(90% coverage minimum), `pip-audit`, frontend lint, tests and build, and a Docker
image build. Commits follow [Conventional Commits](https://www.conventionalcommits.org/),
checked by `pre-commit install`.

## Deployment

A push to `main` runs CI and then deploys what changed. The backend image is tagged
with the commit SHA, pushed to ECR and started on EC2 through SSM Run Command.
Configuration comes from SSM Parameter Store. The frontend goes to GitHub Pages.

To roll back, run the "Deploy backend" workflow with the SHA of an earlier image.
This does not revert migrations or data.

### Known limitations

- A single instance: a release can cause a short interruption, and a failed one is
  not rolled back automatically.
- Redis is required: if it is down, the API fails.
- No password reset or e-mail verification yet.
- AWS resources were created in the console, not as code.
- The rollback procedure has not been exercised in production.

## Team

| Name                | Role                |
| ------------------- | ------------------- |
| Karim Khelles       | Project Manager     |
| Mateusz Ruszczyński | Backend developer, AWS deployment and CI/CD |
| Vitalii Ivanchenko  | Backend developer   |
| Yulya Nudyk         | Frontend developer  |
| Ewa Karnia          | QA                  |
| Pavlo Kovalenko     | Data analyst        |
