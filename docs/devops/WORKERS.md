# RwandaFitness — Background Workers

## 1. Purpose

This document describes the background job architecture, worker configuration, task execution, monitoring, failure handling and operational procedures for RwandaFitness V2.

The main objectives are to:

- Separate background processing from HTTP requests.
- Maintain independent processing queues.
- Prevent duplicate notifications.
- Support controlled task retries.
- Recover from temporary infrastructure failures.
- Protect database consistency.
- Prevent unintended newsletter delivery.
- Provide reliable background automation.

## 2. Technology stack

| Component | Technology |
|---|---|
| Application framework | Django |
| Background job framework | Procrastinate |
| Procrastinate version | 3.12.0 |
| Database | PostgreSQL 16 |
| Task scheduling | Procrastinate periodic tasks |
| Process management | systemd |
| Logging | Python logging and systemd journal |

Procrastinate uses PostgreSQL for background job storage and coordination.

Redis and Celery are not required by the current background job architecture.

## 3. Background processing architecture

```text
Django Application
        |
        v
Procrastinate
        |
        v
PostgreSQL
        |
        +-- newsletter queue
        |       |
        |       +-- Newsletter Worker
        |               |
        |               +-- Email delivery
        |
        +-- contests queue
                |
                +-- Contests Worker
                        |
                        +-- Contest closure
                        +-- Notification processing
                        +-- Notification reconciliation
```

Each worker processes its assigned queue.

Both workers share the same PostgreSQL infrastructure but have independent application responsibilities.

Queue separation does not provide complete resource isolation because both workers share database connections, CPU and memory.

## 4. Queue configuration

| Queue | Worker name | Production concurrency |
|---|---|---:|
| `newsletter` | `newsletter-worker` | 1 |
| `contests` | `contests-worker` | 1 |

Production concurrency is intentionally conservative.

Concurrency must be increased only after measuring database utilization, CPU usage, memory consumption and task processing performance.

## 5. Newsletter worker

### Responsibilities

The Newsletter worker is responsible for:

- Dispatching authorized newsletter campaigns.
- Processing scheduled campaigns.
- Delivering newsletter emails in batches.
- Maintaining campaign processing states.
- Tracking individual delivery results.
- Identifying unresolved deliveries.

### Registered tasks

| Task | Responsibility |
|---|---|
| `newsletter.tasks.dispatch_newsletter_campaigns` | Identify and enqueue dispatchable campaigns |
| `newsletter.tasks.process_newsletter_campaign` | Process campaign deliveries |

The newsletter dispatcher is scheduled every minute.

Campaign processing uses batches of 50 deliveries.

Campaign-specific locks and queueing locks are used to reduce duplicate processing.

### Delivery safety

Newsletter delivery involves an external SMTP service.

A temporary failure may occur after the SMTP provider accepts a message but before the application records successful delivery.

Automatically retrying such an uncertain delivery could send duplicate emails.

Unresolved deliveries must therefore be investigated before being retried.

The current architecture does not guarantee exactly-once external email delivery.

## 6. Contests worker

### Responsibilities

The Contests worker is responsible for:

- Automatically closing expired contests.
- Creating missing collective notification jobs.
- Dispatching pending notification jobs.
- Processing notifications in batches.
- Retrying failed notification jobs.
- Reconciling missing individual notifications.

Winner selection, publication and result finalization remain controlled business operations.

The worker does not automatically select or publish winners.

### Registered tasks

| Task | Responsibility |
|---|---|
| `contests.tasks.close_expired_contests` | Close expired published contests |
| `contests.tasks.dispatch_contest_jobs` | Reconcile and dispatch collective notification jobs |
| `contests.tasks.process_contest_notification_job` | Process a notification batch |
| `contests.tasks.reconcile_individual_notifications` | Recover missing individual notifications |

### Scheduling

| Operation | Frequency |
|---|---|
| Expired contest closure | Every minute |
| Collective notification dispatch | Every minute |
| Individual notification reconciliation | Every five minutes |

Actual execution may be delayed by worker availability, database availability or queue backlog.

## 7. Contest lifecycle

```text
DRAFT
  |
  v
PUBLISHED
  |
  | Automatic or authorized manual closure
  v
CLOSED
  |
  | Authorized draw
  v
COMPLETED
  |
  | Authorized result finalization
  v
Finalized results
```

Result finalization is represented by finalization metadata rather than a separate contest status.

Contest closure and result finalization create persistent notification jobs.

The Contests worker processes those jobs asynchronously.

## 8. Persistent contest notification jobs

The `ContestNotificationJob` model stores the progress of collective notification operations.

### Job types

| Type | Responsibility |
|---|---|
| `closure` | Notify participants that the contest has ended |
| `results` | Notify participants that finalized results are available |

A unique database constraint prevents multiple jobs of the same type for the same contest.

### Job states

| Status | Description |
|---|---|
| `PENDING` | Waiting for processing |
| `PROCESSING` | Processing has started |
| `COMPLETED` | All eligible records have been processed |
| `FAILED` | Processing failed and requires another attempt |

### Job progress

Each notification job maintains:

- Last processed participation ID.
- Processed record count.
- Created notification count.
- Existing notification count.
- Skipped record count.
- Processing attempt count.
- Consecutive failure count.
- Next attempt timestamp.
- Processing start timestamp.
- Completion timestamp.
- Last error information.

The default notification batch size is 500.

Cursor-based processing avoids loading all contest participants into memory.

## 9. Notification deduplication

Contest notifications use persistent deduplication keys.

The `Notification` model contains a unique `deduplication_key` field.

Examples:

```text
contest:42:participation:120
contest:42:closed:user:15
contest:42:results:user:15
contest:42:winner:8:published
contest:42:winner:8:delivered
```

These identifiers are illustrative.

The notification service uses database-backed uniqueness to prevent duplicate notification records.

### Notification types

| Type | Trigger |
|---|---|
| `contest_participation` | Successful contest participation |
| `contest_closed` | Contest closure |
| `contest_winner` | Authorized winner publication |
| `contest_results` | Finalized results |
| `contest_prize_delivered` | Confirmed prize delivery |

Contest notifications are currently in-app notifications.

Email and push notification delivery are not included in the current Contests notification implementation.

Deduplication depends on retaining the corresponding notification records or another persistent record of their keys.

Notification deletion policies must be reviewed before production activation.

## 10. Retry strategy

Failed collective notification jobs use application-level retries.

The retry delay increases exponentially according to consecutive failures.

| Consecutive failures | Retry delay |
|---:|---:|
| 1 | 60 seconds |
| 2 | 120 seconds |
| 3 | 240 seconds |
| 4 | 480 seconds |
| 5 | 960 seconds |
| 6 | 1,920 seconds |
| 7 or more | 3,600 seconds |

The maximum retry delay is one hour.

The dispatcher identifies jobs whose next attempt timestamp has been reached.

Successful processing resets the consecutive failure counter.

Processing history and accumulated progress are preserved.

There is currently no automatic maximum retry count for persistent contest notification jobs.

Repeated failures require monitoring and operational investigation.

## 11. Notification reconciliation

Reconciliation provides recovery when a notification or notification job was not created successfully during its original business operation.

### Collective reconciliation

The dispatcher identifies:

- Closed or completed contests missing closure notification jobs.
- Completed contests with finalized results missing result notification jobs.

Missing jobs are created using the normal notification job creation service.

### Individual reconciliation

The individual reconciliation task identifies missing notifications associated with:

- Accepted contest participation.
- Published winners.
- Delivered prizes associated with published winners.

Existing deduplication keys prevent unnecessary duplicate notification creation.

Reconciliation is designed to provide eventual recovery rather than immediate delivery guarantees.

## 12. Automation feature flags

Background automation is controlled through environment variables.

```dotenv
NEWSLETTER_SENDING_ENABLED=false
CONTESTS_AUTOMATION_ENABLED=false
```

| Variable | Responsibility |
|---|---|
| `NEWSLETTER_SENDING_ENABLED` | Enable newsletter dispatch and processing |
| `CONTESTS_AUTOMATION_ENABLED` | Enable automatic contest background processing |

Both flags are disabled by default in application configuration.

Enabling a flag does not automatically start its systemd worker.

Starting a worker does not automatically enable a disabled feature flag.

Feature flag changes require restarting the affected processes to reload application settings.

Feature flags do not necessarily interrupt work that is already executing.

To suspend processing reliably, stop the corresponding worker and verify its state.

## 13. Local development

Development worker scripts are located in:

```text
rwandafitness-backend/scripts/dev/
```

### Newsletter worker

From the backend directory:

```powershell
.\scripts\dev\worker-newsletter.ps1
```

### Contests worker

```powershell
.\scripts\dev\worker-contests.ps1
```

### Custom concurrency

```powershell
.\scripts\dev\worker-contests.ps1 -Concurrency 2
```

Local workers require PostgreSQL.

SQLite may be used for some Django development activities but is not suitable for running the Procrastinate workers.

Development workers must use an isolated development database.

Newsletter development must use a safe email backend, such as Django's console or in-memory email backend.

Never connect a development worker to the production database.

## 14. Production systemd services

Worker definitions are maintained in:

```text
rwandafitness-backend/deploy/systemd/
```

| File | Responsibility |
|---|---|
| `rwandafitness-newsletter.service` | Newsletter worker |
| `rwandafitness-contests.service` | Contests worker |
| `rwandafitness-newsletter-cleanup.service` | Newsletter job cleanup |
| `rwandafitness-newsletter-cleanup.timer` | Scheduled cleanup |

The proposed worker configurations include:

- Dedicated application user.
- Explicit working directory.
- Explicit queue selection.
- PostgreSQL readiness checks.
- Unbuffered Python output.
- Automatic process restart.
- Restart delay.
- Graceful shutdown configuration.

The proposed restart policy is:

```ini
Restart=always
RestartSec=15
TimeoutStopSec=120
```

This policy is intended to recover from unexpected worker exits, including exits with a successful process status.

An explicit systemd stop operation does not trigger an automatic restart.

The updated worker definitions have been prepared locally but have not yet been installed in production.

Graceful shutdown behavior and command-line options must be verified against the installed Procrastinate version.

## 15. Worker installation

The following commands are reference procedures for an approved production release.

They must not be executed before systemd validation, application deployment and database migrations are complete.

From the production backend directory:

```bash
sudo systemd-analyze verify \
    deploy/systemd/rwandafitness-contests.service
```

Install the Contests worker definition:

```bash
sudo install -m 644 \
    deploy/systemd/rwandafitness-contests.service \
    /etc/systemd/system/rwandafitness-contests.service
```

Reload systemd configuration:

```bash
sudo systemctl daemon-reload
```

Installing a service definition does not activate the worker.

Activation requires a separate operational decision.

Existing Newsletter service definitions must be backed up and reviewed before replacement.

## 16. Worker management

### Inspect worker status

```bash
systemctl status rwandafitness-newsletter.service
```

```bash
systemctl status rwandafitness-contests.service
```

### Stop workers

```bash
sudo systemctl stop rwandafitness-newsletter.service
```

```bash
sudo systemctl stop rwandafitness-contests.service
```

### Start workers

The following commands must only be used after reviewing pending jobs and automation flags.

```bash
sudo systemctl start rwandafitness-newsletter.service
```

```bash
sudo systemctl start rwandafitness-contests.service
```

### Enable startup after reboot

After successful functional validation:

```bash
sudo systemctl enable rwandafitness-contests.service
```

Enabling a service configures automatic startup during subsequent system boots.

It does not start the service immediately unless the `--now` option is supplied.

## 17. Centralized operational scripts

From the production backend directory:

### Infrastructure status

```bash
bash scripts/production/status.sh
```

### Newsletter logs

```bash
bash scripts/production/logs.sh newsletter
```

### Contests logs

```bash
bash scripts/production/logs.sh contests
```

### Combined worker logs

```bash
bash scripts/production/logs.sh workers
```

### Live Contests logs

```bash
bash scripts/production/logs.sh contests -f
```

### Controlled worker restart

```bash
bash scripts/production/restart-services.sh workers
```

The restart script restarts previously active workers only.

It does not activate stopped or uninstalled workers.

## 18. Manual notification job recovery

The Django administration interface provides access to persistent contest notification jobs.

Authorized administrators can inspect:

- Job type and associated contest.
- Processing status.
- Processing progress.
- Notification counters.
- Failure counters.
- Last error information.
- Next retry timestamp.

Failed jobs can be scheduled for an immediate retry using the dedicated administrative action.

This action:

- Requires appropriate permissions.
- Preserves processing progress.
- Preserves previous attempt counters.
- Updates the next attempt timestamp.
- Records the administrative operation.
- Leaves actual processing to the dispatcher.

The administrative action does not bypass the automation feature flag.

Repeated manual retries must not replace investigation of persistent failures.

## 19. Newsletter job retention

Newsletter job cleanup is scheduled using a systemd timer.

```text
rwandafitness-newsletter-cleanup.timer
```

The existing cleanup command is:

```bash
env/bin/python manage.py cleanup_newsletter_jobs --days 7
```

The timer runs daily.

Its persistent configuration allows missed scheduled executions to be recovered after downtime.

Before deploying Contests, the cleanup implementation must be reviewed to confirm that:

- Cleanup is restricted to the intended queue.
- Pending jobs are preserved.
- Running jobs are preserved.
- Failed jobs required for investigation are preserved according to policy.
- Contest jobs are not unintentionally deleted.

Application-level notification job retention must be managed separately from Procrastinate job retention.

Cleanup compatibility with multiple queues remains pending validation.

## 20. Production incident record

### Incident: Newsletter worker stopped

Date: 2026-12-08.

Observed behavior:

- PostgreSQL experienced multiple stop and start operations.
- The Newsletter worker encountered a database connection failure.
- The worker subsequently exited with status `0/SUCCESS`.
- The worker remained inactive.

The existing Newsletter service uses:

```ini
Restart=on-failure
```

This policy does not restart a process that exits successfully.

System logs indicate that unattended package upgrades occurred during the same period as the PostgreSQL interruptions.

The package upgrade activity is a probable contributing factor, but the exact causal sequence has not been conclusively established.

### Proposed corrective actions

- Use the updated worker restart policy.
- Add PostgreSQL readiness checks.
- Verify worker recovery after database interruption.
- Monitor worker availability.
- Review pending newsletter campaigns before restarting delivery.
- Review server resource capacity.
- Validate graceful shutdown behavior.

The incident was diagnosed, but the updated production service configuration has not yet been installed.

## 21. Monitoring requirements

A healthy systemd service state alone does not guarantee successful background processing.

Operational monitoring should include:

| Metric | Purpose |
|---|---|
| Worker availability | Detect stopped processes |
| Queue backlog | Detect processing delays |
| Oldest pending job | Detect stalled processing |
| Failed jobs | Identify processing errors |
| Consecutive failures | Detect persistent problems |
| Worker restart count | Detect unstable processes |
| PostgreSQL availability | Detect infrastructure interruptions |
| CPU and memory usage | Detect resource pressure |
| Disk space | Protect database and backup operations |
| Periodic task execution | Confirm automation is running |

Automated monitoring and alerting remain future improvements.

## 22. Production activation checklist

- [ ] PostgreSQL is operational.
- [ ] Database migrations are complete.
- [ ] Worker command-line options are verified.
- [ ] Systemd service definitions pass validation.
- [ ] Production feature flags are reviewed.
- [ ] Pending newsletter campaigns are reviewed.
- [ ] Existing queue backlog is reviewed.
- [ ] Newsletter cleanup is verified for queue isolation.
- [ ] Contest notification deduplication tests pass.
- [ ] Contest notification retry tests pass.
- [ ] Transaction and concurrency tests pass.
- [ ] Worker recovery after PostgreSQL interruption is tested.
- [ ] Graceful worker shutdown is tested.
- [ ] Server resources are sufficient.
- [ ] Worker activation is explicitly approved.

## 23. Known limitations and pending validation

The following items must be addressed before production activation:

- Validate worker execution using PostgreSQL.
- Verify periodic scheduling with separate queues.
- Verify transaction lock ordering in notification job processing.
- Test concurrent notification creation.
- Test notification job recovery after interrupted processing.
- Review notification deletion and deduplication retention.
- Verify Newsletter cleanup queue isolation.
- Validate worker shutdown and restart behavior.
- Verify production systemd configuration.
- Implement queue monitoring and alerting.
- Measure resource consumption under realistic workloads.

## 24. Implementation status

Last updated: 2026-12-12.

| Component | Status |
|---|---|
| Procrastinate integration | Implemented |
| Newsletter worker | Existing production service |
| Newsletter worker recovery | Pending |
| Contests worker | Implemented locally |
| Separate queue configuration | Prepared |
| Persistent notification jobs | Implemented |
| Notification deduplication | Implemented |
| Retry strategy | Implemented |
| Notification reconciliation | Implemented |
| Administrative retry action | Implemented |
| Worker development scripts | Prepared |
| Updated systemd definitions | Prepared locally |
| Registered task verification | Passed |
| PostgreSQL worker execution tests | Pending |
| Concurrency tests | Pending |
| Cleanup compatibility review | Pending |
| Production Contests activation | Pending |
| Automated monitoring | Pending |

Implementation status does not imply production readiness.

## 25. Related documentation

- [Production Deployment](DEPLOYMENT.md)
- [Incident Recovery](RECOVERY.md)
- [Newsletter Architecture](../adr/ADR-001-newsletter.md)
- [Contests Architecture](../adr/ADR-002-contests.md)
- [Newsletter Documentation](../NEWSLETTER.md)

---

RwandaFitness — MUJECLA Studios inc.