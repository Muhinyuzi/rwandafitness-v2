# RwandaFitness Roadmap

**Updated:** November 28, 2026  
**Company:** MUJECLA Studios inc.  
**Current focus:** Production readiness, content and user acquisition in Kigali.

## 1. Completed

### Infrastructure
- [x] Django backend and REST API
- [x] Next.js frontend
- [x] Environment variables (.env)
- [x] SQLite / PostgreSQL configuration support
- [x] Brevo SMTP integration
- [x] DigitalOcean deployment (existing platform)
- [x] XML sitemap validation

### Authentication
- [x] User registration
- [x] Login / logout
- [x] Email verification
- [x] Forgot and reset password
- [x] Expiring verification and reset tokens
- [x] Client and coach roles

### Core Features
- [x] Coach profiles
- [x] Gym listings
- [x] Articles
- [x] English and Kinyarwanda article support
- [x] About page
- [x] Image uploads
- [x] Coaching request workflow and client request page

### Newsletter
- [x] Subscription, email confirmation and unsubscribe
- [x] English and Kinyarwanda support
- [x] Campaign management in Django Admin
- [x] HTML and plain-text email templates
- [x] Test email submission
- [x] Audience selection: all subscribers, coaches, clients, both roles or custom recipients
- [x] Consent, language and role eligibility checks
- [x] Recipient preparation and duplicate prevention
- [x] Batch delivery and interrupted-delivery recovery
- [x] Sending enable/disable configuration
- [x] Brevo domain authentication and verified sending identities
- [x] 69 newsletter automated tests passing locally
- [x] Technical documentation: NEWSLETTER.md

## 2. Phase 1 — Production Readiness (Immediate)

- [ ] Verify that changing an audience in Django Admin invalidates the previous test email, including custom-recipient-only changes.
- [ ] Verify Contact Us form and notification delivery.
- [ ] Deploy the latest backend and frontend changes to DigitalOcean.
- [ ] Apply database migrations and verify production PostgreSQL configuration.
- [ ] Verify HTTPS, domain, static and media files, environment variables and backups.
- [ ] Verify newsletter logo and public links in production emails.
- [ ] Configure a valid mailing address and working contact/reply address.
- [ ] Test subscription, confirmation and unsubscribe in both languages in production.
- [ ] Verify mobile layout.
- [ ] Run a controlled first campaign to one consenting test recipient.

Keep collective sending disabled until production checks are complete. Use an explicit campaign ID for manual sending; do not enable automatic scheduling yet.

## 3. Phase 2 — Market Launch and Validation (High Priority)

### Content and partnerships
- [ ] Produce high-quality coaching videos in Kigali.
- [ ] Obtain filming permissions and participant consent.
- [ ] Publish articles, coach interviews and gym features.
- [ ] Invite coaches and gyms to join the platform.
- [ ] Import relevant legacy content where rights permit.
- [ ] Maintain a realistic editorial calendar.

### Acquisition
- [ ] Test a focused offer: Find a coach in Kigali.
- [ ] Use a short landing-page video and Browse Coaches call to action.
- [ ] Test a small Meta advertising campaign after conversion tracking is ready.
- [ ] Promote content on social media and YouTube.
- [ ] Send relevant newsletters to consenting recipients.

### Success metrics
Track active coach profiles, qualified coaching requests, coach response rate, completed coaching engagements where measurable, acquisition cost and newsletter engagement. Establish a baseline before setting numerical targets or increasing advertising spend.

## 4. Phase 3 — MVP Improvements Based on Feedback

Existing dashboard and request features must be audited before implementing missing items. The following are candidates, not confirmed missing features.

### Reviews & Ratings
- [ ] Verify or implement coach ratings (1–5 stars), client reviews, average rating and review count.
- [ ] Restrict reviews to eligible clients and prevent abuse.

### Dashboards
- [ ] Audit coach received requests, status management, profile management, gallery, availability and reviews.
- [ ] Audit client My Requests, favorite coaches, favorite gyms and reviews.

### Search & Filters
- [ ] Audit search and filters for coaches, gyms, articles, cities and specialties.
- [ ] Prioritize improvements that help clients find and contact coaches.

### Notifications
- [ ] Audit coaching request email notifications.
- [ ] Improve notifications where user feedback demonstrates a need.
- [ ] Consider in-app notifications later.

## 5. Phase 4 — Platform Enrichment

### Coaches
- Certifications, social links, gallery and programs.

### Gyms
- Gallery, opening hours, equipment, Google Maps and contact information.

### Articles
- Categories, search, featured articles and related articles.

### Programs
- Workout plans, nutrition plans and fitness challenges.

Audit existing functionality before starting each item. Implement only when supported by user needs.

## 6. Phase 5 — Monetization Experiments

Potential models to validate, not commitments:
- Sponsored gym or coach features with clear disclosure.
- Paid visibility or professional coach subscriptions once demand is demonstrated.
- Local fitness brand partnerships and sponsored video content.
- YouTube monetization subject to eligibility and audience growth.

Avoid building a complex payment system before validating willingness to pay.

## 7. Future Ideas

- Mobile application
- Online coaching
- Payments
- Events
- Fitness marketplace
- AI workout recommendations
- Automated newsletter scheduling and sending authorization

## Priority Order

1. Finish production validation of Newsletter and Contact Us.
2. Deploy latest changes safely.
3. Produce content and onboard coaches and gyms in Kigali.
4. Acquire clients and measure coaching requests.
5. Improve conversion and fix user-reported issues.
6. Validate monetization opportunities.
7. Expand features according to demonstrated demand.

## Maintenance

- Keep NEWSLETTER.md as the detailed technical reference for newsletter operations.
- Update this roadmap when work is verified, not merely implemented.
- Keep secrets out of Git.
- Maintain automated tests, backups and production monitoring.

**Status note:** Newsletter tests passed locally (69/69). Production deployment of the latest changes, admin audience invalidation and live collective delivery remain unverified. The existing roadmap does not establish the exact completion status of every dashboard, review, search or notification feature; those items require an audit.

## Background Jobs & Asynchronous Processing

### Technology Stack

- PostgreSQL as the job queue backend
- Procrastinate for asynchronous task processing
- Django integration
- Systemd for worker management in production
- No Redis or Celery dependency

### Completed

- [x] Newsletter management command
- [x] Batch email processing
- [x] Duplicate delivery protection
- [x] Interrupted delivery recovery
- [x] Recipient eligibility verification
- [x] Newsletter automated tests (69 tests passed)

### Phase 1 — Procrastinate Integration

- [ ] PostgreSQL development environment
- [ ] Install and configure Procrastinate
- [ ] Configure Django integration
- [ ] Apply Procrastinate database migrations
- [ ] Create and test a background task
- [ ] Configure worker
- [ ] Configure task queues
- [ ] Concurrent execution protection
- [ ] Background job logging

### Phase 2 — Newsletter Automation

- [ ] Explicit campaign sending authorization
- [ ] Newsletter background tasks
- [ ] Scheduled campaign processing
- [ ] Automatic batch processing
- [ ] Safe retry policies
- [ ] Background job integration tests

### Phase 3 — Transactional Emails & Notifications

- [ ] Asynchronous email verification
- [ ] Asynchronous password reset emails
- [ ] Asynchronous newsletter confirmation emails
- [ ] Asynchronous coaching notifications
- [ ] Asynchronous contact form notifications

### Phase 4 — Production & Maintenance

- [ ] Systemd worker service
- [ ] Automatic worker restart
- [ ] Background job monitoring
- [ ] Failed job management
- [ ] Expired token cleanup
- [ ] Old job cleanup
- [ ] Production deployment
- [ ] Technical documentation

### Future Improvements

- [ ] Asynchronous image processing
- [ ] Periodic statistics generation
- [ ] Automated activity reports
- [ ] Scheduled notifications
- [ ] Multiple workers if required
