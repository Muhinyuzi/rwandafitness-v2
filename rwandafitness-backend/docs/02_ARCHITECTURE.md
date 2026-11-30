# RwandaFitness — Architecture

Last updated: November 28, 2026

## Stack

### Frontend
- Next.js
- TypeScript
- Tailwind CSS
- next-intl (English and Kinyarwanda)

### Backend
- Django
- Django REST Framework
- Token Authentication

### Database
- SQLite for current local development
- PostgreSQL for production
- PostgreSQL required for background job integration and integration testing

### Email
- Brevo SMTP
- Transactional emails
- Newsletter campaigns
- Authenticated sending domain

### Media
- Django media files for local development
- Cloud storage planned; production media configuration to be verified

### Background Jobs (Planned)
- Procrastinate with Django integration
- PostgreSQL-backed job queue
- Systemd worker service on DigitalOcean
- No Redis or Celery required for this design

## Current High-Level Architecture

```text
User Browser
    |
Next.js Frontend
    |
Django REST API / Django Admin
    |-- Database
    |-- Brevo SMTP
    `-- Media Storage

Manual Django Management Command
    `-- Newsletter Delivery Services
        |-- Database
        `-- Brevo SMTP
```

## Target High-Level Architecture

```text
User Browser
    |
Next.js Frontend
    |
Django REST API / Django Admin
    |-- Media Storage
    `-- PostgreSQL
        |-- Application Data
        `-- Procrastinate Job Queue
                |
        Procrastinate Worker (systemd)
                |
        Django Business Services
                |-- PostgreSQL
                `-- Brevo SMTP
```

The worker is a separate process. Existing Django services remain responsible for business rules. Procrastinate will handle background execution and periodic scheduling.

## Main Modules

| Module | Responsibility | Status |
|---|---|---|
| accounts | Authentication, verification, password reset | Implemented |
| coaches | Coach profiles | Implemented |
| gyms | Gym profiles | Implemented |
| articles | Multilingual editorial content | Implemented |
| requests_app | Coaching requests | Implemented |
| newsletter | Subscriptions, audiences, campaigns and deliveries | Implemented; production validation pending |
| programs | Workout and nutrition programs | Planned / implementation to verify |
| core | Shared functionality | Listed in original architecture; scope to verify |

## Authentication Flow

```text
Register
  -> Email Verification
  -> Login
  -> Authenticated API Requests
```

## Password Reset Flow

```text
Forgot Password
  -> Django generates reset token
  -> Brevo Email
  -> Reset Link
  -> New Password
```

Verification and reset tokens expire. Transactional email delivery is currently synchronous; background execution is planned.

## Newsletter Architecture

### Data Models
- Subscriber: email, language, consent status and subscription tokens.
- NewsletterCampaign: content, language, audience, schedule and campaign status.
- NewsletterDelivery: individual recipient snapshot, delivery status and attempt tracking.

### Public API
- POST /api/newsletter/subscribe/
- POST /api/newsletter/confirm/
- POST /api/newsletter/unsubscribe/

### Campaign Flow

```text
Draft
  -> Select Audience and Language
  -> Send Test Email
  -> Prepare Campaign
  -> Ready
  -> Manual Sending Command
  -> Sending
  -> Sent / Partial / Failed / Canceled
```

Audience options: all subscribers, all coaches, all clients, coaches and clients, custom selection. Only active, confirmed subscribers matching the campaign language are eligible. Role-based audiences also require active, email-verified accounts.

Preparation creates delivery records without sending emails. Recipient eligibility is checked again before submission. Uncertain SMTP outcomes are not automatically retried.

### Current Execution

```bash
python manage.py send_newsletters --campaign-id 1 --dry-run
```

Replace the example campaign ID with the intended campaign. Real sending requires valid production configuration and explicit enabling of newsletter sending. Keep sending disabled until production checks are complete.

## Background Job Design (Planned)

- Install and configure Procrastinate using PostgreSQL.
- Add explicit campaign sending authorization before automatic scheduling. Ready alone must not authorize automatic sending.
- Reuse existing newsletter campaign and delivery services.
- Enqueue jobs after successful database transactions, with durable scheduling or reconciliation for enqueue failures.
- Prevent concurrent campaign processing and duplicate jobs; retain database-level delivery protections.
- Use bounded batches and safe retry policies. Do not automatically retry uncertain SMTP submissions.
- Move transactional emails and coaching notifications to background tasks progressively.
- Add periodic token and old-job cleanup, logging, monitoring and failure handling.
- Run a supervised worker through systemd in production.

## Deployment

- DigitalOcean hosting
- PostgreSQL production database
- Environment-specific settings and secrets
- HTTPS, static and media configuration
- Database backups and restore verification
- Separate supervised background worker (planned)

## Security and Reliability

- Keep secrets outside version control.
- Validate newsletter consent and recipient eligibility.
- Preserve unique campaign/email delivery constraints.
- Use PostgreSQL for concurrency testing; SQLite does not provide equivalent row-locking behavior.
- Treat SMTP acceptance as submission, not proof of inbox delivery.
- Recover uncertain deliveries only with the documented worker-stop procedure and manual verification.

## Validation Status

- Newsletter: 69 automated tests passed on November 28, 2026.
- Admin audience-change invalidation: final manual verification pending.
- Production newsletter logo, postal address, contact mailbox and controlled first campaign: verification pending.
- Procrastinate: architectural decision only; installation, worker configuration and integration tests pending.

## Related Documentation

- [ROADMAP.md](ROADMAP.md)
- [NEWSLETTER.md](NEWSLETTER.md)
