# RwandaFitness — Production Deployment

## 1. Purpose

This document describes the production deployment architecture, operational requirements, deployment procedures and safety mechanisms for RwandaFitness V2.

The objectives are to:

- Ensure repeatable deployments.
- Protect production data.
- Minimize service downtime.
- Prevent concurrent deployments.
- Maintain consistent development and production environments.
- Support controlled database migrations.
- Preserve background worker states.
- Provide clear operational and recovery procedures.

## 2. Production architecture

RwandaFitness uses a monorepo architecture containing a Django backend and a Next.js frontend.

### Technology stack

| Component | Technology |
|---|---|
| Backend | Django |
| REST API | Django REST Framework |
| Frontend | Next.js |
| Database | PostgreSQL 16 |
| Background jobs | Procrastinate |
| WSGI server | Gunicorn |
| Reverse proxy | Nginx |
| Service management | systemd |
| Hosting | DigitalOcean |
| Version control | GitHub |
| Production OS | Ubuntu |
| Development OS | Windows |

### Application architecture

```text
Internet
    |
  Nginx
    |
    +-- Next.js (port 3000)
    |
    +-- Gunicorn (127.0.0.1:8000)
            |
          Django
            |
        PostgreSQL 16
            |
            +-- Newsletter Worker
            |
            +-- Contests Worker
```

The Contests worker is prepared locally and has not yet been installed or activated in production.

## 3. Repository structure

```text
rwandafitness-v2/
|
|-- .gitignore
|-- .gitattributes
|
|-- docs/
|   |-- adr/
|   +-- devops/
|       |-- DEPLOYMENT.md
|       |-- WORKERS.md
|       +-- RECOVERY.md
|
|-- rwandafitness-backend/
|   |-- accounts/
|   |-- config/
|   |-- contests/
|   |-- newsletter/
|   |-- notifications/
|   |
|   |-- deploy/
|   |   +-- systemd/
|   |
|   |-- scripts/
|   |   |-- dev/
|   |   +-- production/
|   |
|   |-- manage.py
|   +-- requirements.txt
|
+-- rwandafitness-frontend/
```

## 4. Production environment

### Application paths

| Resource | Path |
|---|---|
| Application user | `rwandafitness` |
| Repository | `/home/rwandafitness/rwandafitness-v2` |
| Backend | `/home/rwandafitness/rwandafitness-v2/rwandafitness-backend` |
| Frontend | `/home/rwandafitness/rwandafitness-v2/rwandafitness-frontend` |
| Python environment | `rwandafitness-backend/env/` |
| PostgreSQL backups | `/home/rwandafitness/backups/postgresql` |
| Installed systemd units | `/etc/systemd/system/` |

Application commands must run under the `rwandafitness` user.

Administrative commands requiring elevated privileges must use `sudo`.

The application must not run as root.

## 5. Production services

| Service | Responsibility |
|---|---|
| `postgresql@16-main.service` | PostgreSQL database |
| `nginx.service` | Reverse proxy |
| `rwandafitness-gunicorn.service` | Django backend |
| `rwandafitness-next.service` | Next.js frontend |
| `rwandafitness-newsletter.service` | Newsletter worker |
| `rwandafitness-contests.service` | Contests worker |
| `rwandafitness-newsletter-cleanup.service` | Newsletter job retention |
| `rwandafitness-newsletter-cleanup.timer` | Scheduled cleanup |

Version-controlled application service definitions are maintained in:

```text
rwandafitness-backend/deploy/systemd/
```

Updating a systemd definition in Git does not automatically update the installed production service.

Service installation and activation require explicit administrative actions.

## 6. Environment configuration

Production configuration is stored in the backend `.env` file.

The file must never be committed to Git.

Important configuration variables include:

```dotenv
DEBUG=False

SECRET_KEY=<production-secret>

DB_ENGINE=postgresql
DB_NAME=<database-name>
DB_USER=<database-user>
DB_PASSWORD=<database-password>
DB_HOST=localhost
DB_PORT=5432

NEWSLETTER_SENDING_ENABLED=false
CONTESTS_AUTOMATION_ENABLED=false
```

These values are examples, not a replacement for the existing production configuration.

Additional configuration is required for allowed hosts, frontend URLs, HTTPS security and email delivery.

Never overwrite production secrets during deployment.

Newsletter sending and Contests automation must be enabled only after explicit operational approval.

## 7. Git workflow

The production branch is:

```text
main
```

Feature development takes place in dedicated branches, such as:

```text
feature/contests
```

The standard workflow is:

```text
Feature development
        |
Local validation
        |
Automated tests
        |
Code review
        |
Merge into main
        |
Production deployment
```

Production deployments must use fast-forward Git updates.

The deployment script rejects:

- Dirty working trees.
- Incorrect production branches.
- Divergent Git histories.
- Concurrent deployments.
- Frontend changes during backend-only deployments.

Never use `git reset --hard` as a routine deployment operation.

Generated Next.js declarations, including `next-env.d.ts`, must not be tracked by Git.

## 8. Development validation

Run the following commands from the backend directory using PowerShell.

### Django validation

```powershell
.\scripts\dev\check.ps1
```

### Automated tests

```powershell
.\scripts\dev\test.ps1
```

### Contests tests

```powershell
.\scripts\dev\test.ps1 -Apps contests
```

### Migration planning

```powershell
.\scripts\dev\migrate.ps1 -PlanOnly
```

### Apply local migrations

```powershell
.\scripts\dev\migrate.ps1
```

### Generate and apply migrations

```powershell
.\scripts\dev\migrate.ps1 -MakeMigrations
```

Development validation must use an isolated development database.

Production databases must never be used for development tests.

## 9. Production scripts

All production scripts are located in:

```text
rwandafitness-backend/scripts/production/
```

| File | Responsibility |
|---|---|
| `services.conf` | Shared production configuration |
| `check.sh` | Production configuration and Django validation |
| `backup-db.sh` | Postgre