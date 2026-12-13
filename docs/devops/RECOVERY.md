# RwandaFitness — Incident Recovery and Disaster Recovery

## 1. Purpose

This document defines the operational procedures for diagnosing production incidents, recovering application services, protecting production data and restoring RwandaFitness after infrastructure or application failures.

The primary objectives are to:

- Protect production data.
- Minimize service downtime.
- Prevent accidental data loss.
- Prevent duplicate newsletter delivery.
- Preserve contest participation and winner information.
- Recover interrupted background processing.
- Maintain application and database consistency.
- Document production incidents.

Data integrity takes priority over rapid service restoration.

## 2. Recovery principles

During a production incident:

1. Identify the affected components.
2. Preserve logs and diagnostic information.
3. Determine whether production data is at risk.
4. Suspend affected background processing when necessary.
5. Identify the last known working application version.
6. Verify available database backups.
7. Apply the smallest appropriate corrective action.
8. Validate application functionality.
9. Restore services progressively.
10. Document the incident.

Never perform destructive database operations without explicit approval.

Never restore a database backup directly over the production database as an initial troubleshooting step.

Never restart all services blindly.

## 3. Production environment

| Component | Configuration |
|---|---|
| Hosting | DigitalOcean |
| Operating system | Ubuntu |
| Application user | `rwandafitness` |
| Application directory | `/home/rwandafitness/rwandafitness-v2` |
| Backend | Django and Gunicorn |
| Frontend | Next.js |
| Database | PostgreSQL 16 |
| Background processing | Procrastinate |
| Reverse proxy | Nginx |
| Process management | systemd |

Production scripts are located in:

```text
rwandafitness-backend/scripts/production/
```

Database backups are stored in:

```text
/home/rwandafitness/backups/postgresql/
```

## 4. Incident severity

| Severity | Description | Example |
|---|---|---|
| P1 — Critical | Production unavailable or data integrity at risk | PostgreSQL failure or suspected data corruption |
| P2 — High | Major application functionality unavailable | Backend API or frontend unavailable |
| P3 — Medium | Background processing unavailable | Newsletter or Contests worker stopped |
| P4 — Low | Limited operational issue | Delayed notification or non-critical warning |

Incident severity must be adjusted according to actual business impact.

A background worker incident may become critical during an active contest or an important newsletter campaign.

## 5. Initial incident diagnosis

Connect to the production server as the application user.

```bash
cd ~/rwandafitness-v2/rwandafitness-backend
```

Once the production scripts have been deployed, inspect the infrastructure:

```bash
bash scripts/production/status.sh
```

Inspect the current application version:

```bash
git -C ~/rwandafitness-v2 status --short

git -C ~/rwandafitness-v2 log -1 --oneline
```

Inspect system resources:

```bash
uptime

free -h

swapon --show

df -h

nproc
```

Check whether a system reboot is required:

```bash
if [ -f /var/run/reboot-required ]; then
    cat /var/run/reboot-required
fi
```

Do not reboot automatically during incident diagnosis.

## 6. Production service diagnosis

Inspect the relevant service states:

```bash
systemctl status postgresql@16-main.service --no-pager

systemctl status nginx.service --no-pager

systemctl status rwandafitness-gunicorn.service --no-pager

systemctl status rwandafitness-next.service --no-pager

systemctl status rwandafitness-newsletter.service --no-pager

systemctl status rwandafitness-contests.service --no-pager
```

The Contests service will not be available until it has been installed in production.

Inspect service restart information:

```bash
systemctl show rwandafitness-newsletter.service \
    -p ActiveState \
    -p SubState \
    -p Result \
    -p NRestarts \
    -p ExecMainStatus
```

An active systemd service does not necessarily indicate a healthy application.

Application-level verification is also required.

## 7. Log inspection

### Backend logs

```bash
bash scripts/production/logs.sh backend
```

### Frontend logs

```bash
bash scripts/production/logs.sh frontend
```

### Newsletter logs

```bash
bash scripts/production/logs.sh newsletter
```

### Contests logs

```bash
bash scripts/production/logs.sh contests
```

### PostgreSQL logs

```bash
bash scripts/production/logs.sh postgres
```

### Nginx logs

```bash
bash scripts/production/logs.sh nginx
```

### Direct systemd journal access

The following command remains available even when application scripts are unavailable:

```bash
sudo journalctl \
    -u rwandafitness-gunicorn.service \
    -n 100 \
    --no-pager \
    --utc
```

Inspect logs for the relevant incident period.

Do not publish logs containing credentials, authentication tokens, email addresses or other personal information.

## 8. PostgreSQL failure

### Symptoms

- Database connection refused.
- Django database exceptions.
- HTTP 500 responses.
- Background worker termination.
- Failed database migrations.
- Interrupted notification processing.

### Diagnosis

Inspect PostgreSQL clusters:

```bash
pg_lsclusters
```

Check database readiness:

```bash
pg_isready -h localhost -p 5432
```

Inspect PostgreSQL logs:

```bash
sudo journalctl \
    -u postgresql@16-main.service \
    -n 100 \
    --no-pager
```

Check available disk space:

```bash
df -h
```

Check system memory:

```bash
free -h
```

If the database is unavailable, identify the cause before restarting it.

Possible causes include:

- Package upgrades.
- Insufficient disk space.
- Memory exhaustion.
- Configuration errors.
- Database process failure.
- Infrastructure interruption.

### Controlled recovery

Suspend background processing when necessary.

```bash
sudo systemctl stop rwandafitness-newsletter.service
```

If the Contests service is installed:

```bash
sudo systemctl stop rwandafitness-contests.service
```

Record which services were active before the incident.

If PostgreSQL is confirmed to be stopped and safe to start:

```bash
sudo systemctl start postgresql@16-main.service
```

Verify readiness:

```bash
pg_isready -h localhost -p 5432
```

Verify Django database connectivity:

```bash
env/bin/python manage.py shell -c '
from django.db import connection

connection.ensure_connection()

print("Database connection: OK")
'
```

Check migration consistency:

```bash
env/bin/python manage.py migrate --check
```

Restore application services only after database connectivity and application compatibility have been verified.

## 9. Backend failure

### Symptoms

- HTTP 502 responses.
- HTTP 500 responses.
- Gunicorn service failure.
- Django startup exceptions.
- Unavailable API endpoints.

### Diagnosis

```bash
systemctl status rwandafitness-gunicorn.service --no-pager
```

```bash
sudo journalctl \
    -u rwandafitness-gunicorn.service \
    -n 100 \
    --no-pager
```

Check Django:

```bash
env/bin/python manage.py check
```

Check dependencies:

```bash
env/bin/python -m pip check
```

Check migrations:

```bash
env/bin/python manage.py migrate --check
```

### Recovery

After identifying and correcting the cause:

```bash
sudo systemctl restart rwandafitness-gunicorn.service
```

Verify service state:

```bash
systemctl is-active rwandafitness-gunicorn.service
```

Verify HTTP availability using the approved production hostname.

The following example assumes that the configured hostname is `rwandafitness.com`:

```bash
curl \
    --silent \
    --output /dev/null \
    --write-out '%{http_code}\n' \
    --max-time 10 \
    -H 'Host: rwandafitness.com' \
    -H 'X-Forwarded-Proto: https' \
    http://127.0.0.1:8000/admin/login/
```

The expected response for this endpoint is HTTP 200.

Also verify public API endpoints and application functionality through Nginx.

## 10. Frontend failure

### Symptoms

- Public website unavailable.
- HTTP 502 responses.
- Next.js startup failure.
- Missing production build.
- Invalid environment configuration.

### Diagnosis

```bash
systemctl status rwandafitness-next.service --no-pager
```

```bash
sudo journalctl \
    -u rwandafitness-next.service \
    -n 100 \
    --no-pager
```

Inspect runtime versions:

```bash
node --version

npm --version
```

Inspect the frontend directory:

```bash
cd ~/rwandafitness-v2/rwandafitness-frontend
```

Verify the presence of the production build:

```bash
ls -ld .next
```

### Recovery

If the existing production build is valid and compatible:

```bash
sudo systemctl restart rwandafitness-next.service
```

If a new build is required, use an approved maintenance window.

Do not overwrite the active `.next` build while the production frontend is serving requests.

The dedicated frontend and combined deployment procedures remain pending implementation.

## 11. Nginx failure

Inspect service state:

```bash
systemctl status nginx.service --no-pager
```

Validate configuration:

```bash
sudo nginx -t
```

Inspect logs:

```bash
sudo journalctl -u nginx.service -n 100 --no-pager
```

If configuration changes are valid and Nginx is already running:

```bash
sudo systemctl reload nginx.service
```

Prefer configuration reload over a full restart when appropriate.

If Nginx is stopped, identify the cause before starting it.

## 12. Newsletter worker recovery

Newsletter recovery requires special precautions because restarting the worker may trigger real email delivery.

### Inspect service state

```bash
systemctl status rwandafitness-newsletter.service --no-pager
```

### Inspect logs

```bash
sudo journalctl \
    -u rwandafitness-newsletter.service \
    -n 100 \
    --no-pager
```

### Inspect the feature flag

From the backend directory:

```bash
env/bin/python manage.py shell -c '
from django.conf import settings

print(
    "NEWSLETTER_SENDING_ENABLED:",
    settings.NEWSLETTER_SENDING_ENABLED
)
'
```

This command does not send emails.

### Review campaign and delivery states

Before restarting the worker, inspect:

- Authorized campaigns.
- Queued campaigns.
- Scheduled campaigns.
- Campaigns currently marked as sending.
- Pending deliveries.
- Unresolved deliveries.
- Existing Procrastinate jobs.

Use the Django administration interface or approved read-only diagnostic commands.

Do not reset all delivery states to pending.

An unresolved delivery may already have been accepted by the SMTP provider.

### Restore the worker

Only after reviewing pending work and obtaining operational approval:

```bash
sudo systemctl start rwandafitness-newsletter.service
```

Monitor the service immediately:

```bash
sudo journalctl \
    -u rwandafitness-newsletter.service \
    -f
```

Stop the worker if unexpected campaign delivery occurs.

## 13. Contests worker recovery

The Contests worker is responsible for automatic closure and notification processing.

It must not automatically select winners or finalize contest results.

### Inspect service state

```bash
systemctl status rwandafitness-contests.service --no-pager
```

### Inspect automation configuration

```bash
env/bin/python manage.py shell -c '
from django.conf import settings

print(
    "CONTESTS_AUTOMATION_ENABLED:",
    settings.CONTESTS_AUTOMATION_ENABLED
)
'
```

### Inspect notification jobs

After the Contests application and its migrations have been deployed:

```bash
env/bin/python manage.py shell -c '
from django.db.models import Count
from contests.models import ContestNotificationJob

for row in (
    ContestNotificationJob.objects
    .values("status")
    .annotate(total=Count("pk"))
    .order_by("status")
):
    print(row)
'
```

This command reports aggregated job states without exposing participant information.

### Inspect failed jobs

```bash
env/bin/python manage.py shell -c '
from contests.models import ContestNotificationJob

jobs = (
    ContestNotificationJob.objects
    .filter(status=ContestNotificationJob.Status.FAILED)
    .order_by("next_attempt_at")
    .values(
        "id",
        "contest_id",
        "job_type",
        "attempts",
        "consecutive_failures",
        "next_attempt_at",
        "last_error",
    )[:20]
)

for job in jobs:
    print(job)
'
```

### Recovery procedure

1. Verify PostgreSQL availability.
2. Verify database migrations.
3. Identify the cause of failed processing.
4. Review the automation feature flag.
5. Review pending and failed jobs.
6. Correct the underlying issue.
7. Restart the worker if approved.
8. Monitor notification processing.

Persistent notification jobs retain processing progress and retry information.

The reconciliation tasks are designed to recover missing notification records.

Do not delete existing notifications or reset job counters as a routine recovery operation.

## 14. Failed deployment recovery

The deployment script reports:

- Failed deployment stage.
- Previous Git commit.
- Target Git commit.
- Previously active services.

Services may remain stopped or partially restored after a deployment failure.

### Initial actions

Record the deployment output.

Inspect the repository:

```bash
cd ~/rwandafitness-v2

git status --short

git log -5 --oneline
```

Inspect migration state:

```bash
cd rwandafitness-backend

env/bin/python manage.py showmigrations

env/bin/python manage.py migrate --plan
```

Inspect service states:

```bash
bash scripts/production/status.sh
```

### Failure before application update

If application code, dependencies and database schema remain unchanged, previously active services may be restored after correcting the underlying problem.

### Failure after application update

If application code or dependencies have changed, verify compatibility before restarting services.

### Failure during migrations

Determine:

- Which migrations completed.
- Which migration failed.
- Whether the failed migration was transactional.
- Whether any partial database changes remain.
- Whether the previous application version is compatible with the current database schema.

Do not assume that a failed migration leaves the entire database unchanged.

### Failure after migrations

Prefer correcting the deployment and completing the release when the database schema is already compatible with the new application version.

A Git rollback alone may not restore application compatibility.

### Important limitation

If Git has already reached the target commit, rerunning the current deployment script may report that the application is already up to date without completing the interrupted deployment.

An explicit recovery or resume procedure is required.

Automatic deployment rollback and resume functionality remain pending implementation.

## 15. Database backup management

Create a database backup:

```bash
bash scripts/production/backup-db.sh
```

List available backups:

```bash
ls -lh ~/backups/postgresql/
```

Identify the most recent backup:

```bash
ls -lt ~/backups/postgresql/
```

Validate an individual archive:

```bash
pg_restore --list /path/to/backup.dump
```

The backup script uses PostgreSQL custom-format archives.

Archive listing validation does not prove that the database can be restored successfully.

Production backup requirements include:

- Restricted file permissions.
- Sufficient storage capacity.
- Regular backup creation.
- Off-site backup copies.
- Backup retention policies.
- Periodic restoration tests.
- Documented recovery procedures.

Automated backup scheduling, off-site storage and retention remain pending implementation.

## 16. PostgreSQL restoration testing

Database restoration must first be tested in an isolated environment.

The following procedure is a reference workflow and has not yet been validated for RwandaFitness production backups.

### Prerequisites

- A valid PostgreSQL backup archive.
- An isolated PostgreSQL server or test environment.
- Sufficient disk space.
- Compatible PostgreSQL client tools.
- Appropriate database privileges.
- No connection to production application services.
- Disabled background automation.
- Safe email configuration.

### Select a backup

```bash
BACKUP_FILE="/absolute/path/to/rwandafitness_backup.dump"
```

Verify the archive:

```bash
test -s "$BACKUP_FILE"

pg_restore --list "$BACKUP_FILE"
```

### Create an isolated restoration database

Run the following commands only against the isolated PostgreSQL instance.

```bash
RESTORE_DB="rwandafitness_restore_test"

createdb \
    --host=localhost \
    --port=5432 \
    --username=restore_operator \
    "$RESTORE_DB"
```

The database name and user are examples.

If the database already exists, stop and select a new unused database name.

### Restore the archive

```bash
pg_restore \
    --host=localhost \
    --port=5432 \
    --username=restore_operator \
    --dbname="$RESTORE_DB" \
    --no-owner \
    --no-privileges \
    --single-transaction \
    --exit-on-error \
    "$BACKUP_FILE"
```

Do not use production credentials for restoration testing.

Do not use destructive restoration options against an existing production database.

### Validate restored data

```bash
psql \
    --host=localhost \
    --port=5432 \
    --username=restore_operator \
    --dbname="$RESTORE_DB" \
    -c "SELECT current_database();"
```

Inspect restored tables:

```bash
psql \
    --host=localhost \
    --port=5432 \
    --username=restore_operator \
    --dbname="$RESTORE_DB" \
    -c "\dt"
```

Configure an isolated Django environment to use the restored database.

Keep the following settings disabled:

```dotenv
NEWSLETTER_SENDING_ENABLED=false
CONTESTS_AUTOMATION_ENABLED=false
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
```

Validate:

- Django migration history.
- User accounts.
- Articles and translations.
- Coach profiles.
- Gym profiles.
- Newsletter campaigns and delivery records.
- Contest definitions, if present in the backup.
- Contest participations.
- Winners and prizes.
- Notification records.
- Background job records.

Do not start background workers against restored production data.

A restoration test is successful only after database and application-level validation.

## 17. Production database restoration

Production database restoration is a controlled disaster recovery operation.

It is not a routine deployment procedure.

Restoring an older backup may remove all changes made after the backup timestamp.

Potentially lost information includes:

- New user registrations.
- Updated profiles.
- Contest participations.
- Winner selections.
- Prize delivery records.
- Newsletter delivery states.
- Notifications.
- Articles and other editorial changes.

### Required procedure

1. Declare a maintenance window.
2. Stop application writes and background processing.
3. Preserve the current database when possible.
4. Identify the correct recovery point.
5. Verify the selected backup.
6. Restore into a separate database.
7. Validate restored data.
8. Verify application version compatibility.
9. Review pending background jobs and external email delivery history.
10. Obtain explicit approval before switching the application to the restored database.
11. Restore services progressively.
12. Monitor application behavior.

Do not delete the original production database until recovery has been verified and the applicable retention requirements have been satisfied.

A fully automated production restoration script is intentionally not provided at this stage.

## 18. Application rollback

Application rollback and database rollback are separate operations.

Before rolling back application code, determine:

- The previous working Git commit.
- The current database schema.
- Whether new migrations are backward-compatible.
- Whether dependencies have changed.
- Whether static assets have changed.
- Whether the frontend build is compatible.
- Whether new background tasks have been queued.

Prefer an approved corrective release when possible.

Do not use the following commands as routine incident recovery operations:

```bash
git reset --hard
```

```bash
git clean -fd
```

These commands may remove uncommitted or untracked files.

Database migration reversal must be evaluated separately.

Some migrations may be irreversible or may destroy production data when reversed.

## 19. Media and configuration recovery

PostgreSQL backups do not include all resources required to restore RwandaFitness.

Additional backup coverage is required for:

| Resource | Recovery requirement |
|---|---|
| Uploaded media | Protected file or object storage backups |
| Backend `.env` | Encrypted configuration backup |
| Frontend environment | Encrypted configuration backup |
| Nginx configuration | Versioned or protected configuration backup |
| systemd definitions | Git repository and installed configuration backup |
| Application source code | GitHub repository |
| TLS configuration | Certificate renewal or restoration procedure |
| Dependency definitions | Version-controlled dependency files |
| Server configuration | Documented infrastructure setup |

Secrets must not be committed to Git.

Database backups may contain personal information and must be protected accordingly.

## 20. Background job recovery after database restoration

Restoring PostgreSQL also restores historical background job and delivery states.

This creates additional risks.

### Newsletter

A restored database may contain deliveries marked as pending even though their emails were already sent after the backup was created.

Automatically restarting the Newsletter worker could send duplicate emails.

Review external delivery history before enabling processing.

### Contests

A restored database may contain:

- Previously open contests.
- Pending notification jobs.
- Outdated participation records.
- Outdated winner publication states.
- Missing prize delivery updates.
- Previously processed Procrastinate jobs.

Review contest business state before enabling automatic closure or notification reconciliation.

Notification deduplication cannot recover information that was lost when an older database backup was restored.

### Required precautions

- Keep both workers stopped.
- Disable both automation feature flags.
- Review restored job states.
- Review business records.
- Resolve inconsistencies.
- Obtain approval before reactivating workers.

## 21. Server resource exhaustion

### Memory diagnosis

```bash
free -h

swapon --show
```

Inspect potential out-of-memory events:

```bash
sudo journalctl -k --since "24 hours ago" |
    grep -Ei 'out of memory|oom-kill|killed process'
```

### Disk diagnosis

```bash
df -h

du -sh ~/backups/postgresql/
```

### CPU diagnosis

```bash
uptime

top
```

### Corrective actions

Depending on the identified cause:

- Reduce non-critical background activity.
- Review worker concurrency.
- Review Gunicorn worker count.
- Review backup storage usage.
- Review application logs.
- Increase server capacity.
- Schedule resource-intensive operations during maintenance windows.

Do not delete database files, application media or backup archives without verifying their purpose and retention requirements.

## 22. Operating system maintenance

Ubuntu security updates may restart infrastructure services.

Inspect package upgrade activity:

```bash
sudo journalctl \
    -u apt-daily-upgrade.service \
    --since "24 hours ago" \
    --no-pager
```

Inspect unattended upgrade logs:

```bash
sudo tail -n 100 \
    /var/log/unattended-upgrades/unattended-upgrades.log
```

Inspect PostgreSQL service events:

```bash
sudo journalctl \
    -u postgresql@16-main.service \
    --since "24 hours ago" \
    --no-pager
```

Security updates must not be disabled solely to avoid application interruptions.

Application services should be configured and tested to recover from temporary infrastructure failures.

Planned reboots must include:

- Backup verification.
- Worker state review.
- Maintenance window approval.
- Post-reboot service verification.
- Application functionality checks.

## 23. Recovery objectives

Recovery objectives define acceptable service interruption and data loss.

| Objective | Definition |
|---|---|
| RTO | Recovery Time Objective — acceptable service recovery duration |
| RPO | Recovery Point Objective — acceptable amount of data loss |

Proposed initial objectives:

| Component | Proposed RTO | Proposed RPO |
|---|---|---|
| Public website | 2 hours | Not applicable to stateless application code |
| Backend API | 2 hours | Dependent on database recovery |
| PostgreSQL | 4 hours | 24 hours |
| Background workers | 4 hours | Dependent on database recovery |
| Uploaded media | 24 hours | 24 hours |

These values are provisional planning targets, not verified service guarantees.

They require approval, automated backups, off-site storage and measured restoration tests.

Active contests and important newsletter campaigns may require stricter recovery objectives.

## 24. Incident record template

Use the following template to document production incidents.

```text
Incident ID:

Date and time (UTC):

Severity:

Affected services:

Detected by:

Symptoms:

Business impact:

Initial observations:

Root cause:

Contributing factors:

Corrective actions:

Recovery verification:

Data integrity impact:

Total downtime:

Preventive actions:

Responsible person:

Incident status:
```

Root causes must be distinguished from assumptions and suspected contributing factors.

## 25. Historical incident

### Incident RF-2026-12-08-001

| Field | Value |
|---|---|
| Date | 2026-12-08 |
| Affected component | Newsletter worker |
| Observed failure | PostgreSQL connection interruption |
| Worker exit status | 0/SUCCESS |
| Previous restart policy | Restart=on-failure |
| Suspected contributing factor | Unattended package upgrades |
| Status | Diagnosed; production recovery pending |

### Observations

PostgreSQL experienced multiple stop and start operations.

The Newsletter worker encountered a database connection failure and subsequently exited successfully.

Because the existing service used `Restart=on-failure`, systemd did not automatically restart the worker.

Package upgrade activity occurred during the same period.

The exact causal relationship between package upgrades and PostgreSQL restarts remains unconfirmed.

### Preventive actions

- Prepare an updated systemd restart policy.
- Add PostgreSQL readiness checks.
- Validate worker recovery after database interruption.
- Review pending campaigns before restoring the Newsletter worker.
- Implement worker availability monitoring.
- Review production server capacity.

The updated service definitions have been prepared locally.

Production installation and activation remain pending.

## 26. Post-recovery checklist

- [ ] PostgreSQL is available.
- [ ] Database connectivity is verified.
- [ ] Database integrity is reviewed.
- [ ] Django migration state is consistent.
- [ ] Gunicorn is operational.
- [ ] Next.js is operational.
- [ ] Nginx is operational.
- [ ] Public website is accessible.
- [ ] API endpoints respond correctly.
- [ ] Authentication works.
- [ ] Uploaded media is accessible.
- [ ] Newsletter campaign states are reviewed.
- [ ] Contests business states are reviewed.
- [ ] Background job states are reviewed.
- [ ] Only approved workers are active.
- [ ] No unexpected email delivery is observed.
- [ ] Notification processing is verified.
- [ ] Application logs are reviewed.
- [ ] Backup availability is confirmed.
- [ ] Incident documentation is completed.

## 27. Implementation status

Last updated: 2026-12-12.

| Component | Status |
|---|---|
| Production diagnostic scripts | Prepared |
| Bash syntax validation | Passed |
| PostgreSQL backup script | Prepared |
| Backup archive validation | Implemented in script |
| Production backup execution test | Pending |
| Database restoration test | Pending |
| Off-site backup storage | Pending |
| Automated backup scheduling | Pending |
| Backup retention policy | Pending |
| Media backup strategy | Pending |
| Deployment rollback procedure | Documented, not validated |
| Deployment resume procedure | Pending implementation |
| Newsletter incident diagnosis | Completed |
| Newsletter production recovery | Pending |
| Updated worker restart configuration | Prepared locally |
| Contests worker recovery tests | Pending |
| Automated monitoring | Pending |
| Disaster recovery exercise | Pending |
| Recovery objectives | Proposed, not validated |

This document provides operational guidance.

It must not be interpreted as evidence that all recovery procedures have been successfully tested.

## 28. Related documentation

- [Production Deployment](DEPLOYMENT.md)
- [Worker Management](WORKERS.md)
- [Newsletter Architecture](../adr/ADR-001-newsletter.md)
- [Contests Architecture](../adr/ADR-002-contests.md)
- [Newsletter Documentation](../NEWSLETTER.md)

---

RwandaFitness — MUJECLA Studios inc.