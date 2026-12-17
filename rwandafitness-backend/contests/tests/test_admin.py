from datetime import timedelta
from unittest.mock import Mock, patch

from django.contrib import admin
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from contests.models import (
    Choice, Contest, ContestDraw, ContestEvent, ContestNotificationJob,
    Participation, Prize, Question, Winner, Sponsor,
)
from contests.admin import ParticipationAnswerInline, WinnerInline
from .factories import (
    create_admin, create_staff, create_user, create_contest,
    create_open_contest, create_completed_contest, create_prize,
    create_question, create_draw, create_winner, create_notification_job,
    create_sponsor, create_contest_sponsor,
)


@override_settings(CONTESTS_AUTOMATION_ENABLED=False, NEWSLETTER_SENDING_ENABLED=False)
class AdminTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = create_admin()
        cls.draft = create_contest()
        cls.published = create_open_contest()
        cls.completed = create_completed_contest()

    def request(self, user=None, data=None):
        request = RequestFactory().post('/admin/', data or {})
        request.user = user if user is not None else self.operator
        return request

    def model_admin(self, model):
        return admin.site._registry[model]

    def staff(self, *permissions):
        user = create_staff()
        user.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='contests', codename__in=permissions,
        ))
        return user


class ContestAdminTests(AdminTestCase):
    def test_status_and_finalization_are_readonly(self):
        fields = self.model_admin(Contest).get_readonly_fields(self.request(), self.draft)
        self.assertTrue({'status', 'results_finalized_at', 'results_finalized_by', 'created_by'}.issubset(fields))

    def test_non_draft_fields_are_readonly(self):
        for contest in (self.published, self.completed):
            with self.subTest(status=contest.status):
                fields = self.model_admin(Contest).get_readonly_fields(self.request(), contest)
                self.assertTrue({'title', 'slug', 'contest_type', 'starts_at', 'ends_at', 'draw_at', 'minimum_score_percentage'}.issubset(fields))
                self.assertNotIn('is_featured', fields)
                self.assertNotIn('cover_image', fields)

    def test_draft_can_be_deleted(self):
        self.assertTrue(self.model_admin(Contest).has_delete_permission(self.request(), self.draft))

    def test_published_cannot_be_deleted(self):
        self.assertFalse(self.model_admin(Contest).has_delete_permission(self.request(), self.published))

    def test_bulk_delete_disabled(self):
        self.assertNotIn('delete_selected', self.model_admin(Contest).get_actions(self.request()))

    def test_non_draft_has_no_inlines(self):
        self.assertEqual(self.model_admin(Contest).get_inline_instances(self.request(), self.published), [])

    def test_draft_has_inlines(self):
        self.assertEqual(len(self.model_admin(Contest).get_inline_instances(self.request(), self.draft)), 4)

    def test_stale_save_preserves_published_status_and_title(self):
        obj = Contest.objects.get(pk=self.draft.pk)
        Contest.objects.filter(pk=obj.pk).update(status=Contest.Status.PUBLISHED)
        original_title = obj.title
        obj.title = 'Unauthorized change'
        obj.is_featured = True
        self.model_admin(Contest).save_model(self.request(), obj, Mock(changed_data=['title', 'is_featured']), True)
        obj.refresh_from_db()
        self.assertEqual(obj.status, Contest.Status.PUBLISHED)
        self.assertEqual(obj.title, original_title)
        self.assertTrue(obj.is_featured)

    def test_draw_permissions(self):
        ma = self.model_admin(Contest)
        required = ('change_contest', 'add_contestdraw', 'add_winner')
        for missing in required:
            with self.subTest(missing=missing):
                self.assertFalse(ma.has_draw_permission(self.request(self.staff(*(p for p in required if p != missing)))))
        self.assertTrue(ma.has_draw_permission(self.request(self.staff(*required))))

    def test_finalization_permissions(self):
        ma = self.model_admin(Contest)
        required = ('change_contest', 'view_contestdraw', 'view_winner', 'view_participation', 'view_prize')
        for missing in required:
            with self.subTest(missing=missing):
                self.assertFalse(ma.has_finalize_permission(self.request(self.staff(*(p for p in required if p != missing)))))
        self.assertTrue(ma.has_finalize_permission(self.request(self.staff(*required))))

    def test_statistics_permissions(self):
        ma = self.model_admin(Contest)
        required = ('view_contest', 'view_contestevent', 'view_participation', 'view_winner')
        for missing in required:
            with self.subTest(missing=missing):
                request = self.request(self.staff(*(p for p in required if p != missing)))
                self.assertFalse(ma.has_statistics_permission(request))
                self.assertNotIn('statistics_link', ma.get_list_display(request))
        self.assertTrue(ma.has_statistics_permission(self.request(self.staff(*required))))

    def test_statistics_view_rejects_unauthorized_staff(self):
        with self.assertRaises(PermissionDenied):
            self.model_admin(Contest).statistics_view(self.request(self.staff('view_contest')), self.draft.pk)

    def test_participant_counts_hidden_without_permission(self):
        fields = self.model_admin(Contest).get_fieldsets(self.request(self.staff('view_contest')), self.draft)
        statistics = dict(fields)['Statistics']['fields']
        self.assertNotIn('participants_count', statistics)
        self.assertNotIn('eligible_participants_count', statistics)

    @patch('contests.admin.finalize_contest_results')
    def test_finalization_requires_confirmation(self, service):
        response = self.model_admin(Contest).finalize_selected_contest_results(
            self.request(data={'apply': '1'}), Contest.objects.filter(pk=self.completed.pk))
        self.assertTrue(response.context_data['form'].errors)
        service.assert_not_called()

    @patch('contests.admin.finalize_contest_results')
    def test_unassigned_prizes_require_reason(self, service):
        response = self.model_admin(Contest).finalize_selected_contest_results(
            self.request(data={'apply': '1', 'confirm': 'on', 'allow_unassigned_prizes': 'on'}),
            Contest.objects.filter(pk=self.completed.pk))
        self.assertIn('reason', response.context_data['form'].errors)
        service.assert_not_called()

    @patch('contests.admin.finalize_contest_results')
    def test_finalization_delegates_to_service(self, service):
        ma = self.model_admin(Contest)
        with patch.object(ma, 'message_user'):
            ma.finalize_selected_contest_results(
                self.request(data={'apply': '1', 'confirm': 'on', 'allow_unassigned_prizes': 'on', 'reason': '  No candidates  '}),
                Contest.objects.filter(pk=self.completed.pk))
        service.assert_called_once_with(contest_id=self.completed.pk, operator=self.operator, allow_unassigned_prizes=True, reason='No candidates')


class ReadOnlyAdminTests(AdminTestCase):
    def test_readonly_models(self):
        for model in (Choice, Participation, ContestDraw, Winner, ContestEvent, ContestNotificationJob):
            with self.subTest(model=model.__name__):
                ma = self.model_admin(model)
                request = self.request()
                self.assertFalse(ma.has_add_permission(request))
                self.assertFalse(ma.has_change_permission(request))
                self.assertFalse(ma.has_delete_permission(request))
                self.assertNotIn('delete_selected', ma.get_actions(request))

    def test_readonly_inlines(self):
        for inline_class, parent in ((ParticipationAnswerInline, Participation), (WinnerInline, ContestDraw)):
            inline = inline_class(parent, admin.site)
            request = self.request()
            self.assertFalse(inline.has_add_permission(request))
            self.assertFalse(inline.has_change_permission(request))
            self.assertFalse(inline.has_delete_permission(request))

    def test_prizes_and_questions_are_editable_only_in_draft(self):
        for model, factory in ((Prize, create_prize), (Question, create_question)):
            ma = self.model_admin(model)
            for contest in (self.draft, self.published, self.completed):
                with self.subTest(model=model.__name__, status=contest.status):
                    obj = factory(contest=contest)
                    expected = contest.status == Contest.Status.DRAFT
                    self.assertEqual(ma.has_change_permission(self.request(), obj), expected)
                    self.assertEqual(ma.has_delete_permission(self.request(), obj), expected)
            self.assertNotIn('delete_selected', ma.get_actions(self.request()))


class WinnerAdminTests(AdminTestCase):
    def setUp(self):
        self.winner = create_winner(draw=create_draw(contest=self.completed))
        self.ma = self.model_admin(Winner)
        self.qs = Winner.objects.filter(pk=self.winner.pk)

    def test_view_only_staff_cannot_manage(self):
        request = self.request(self.staff('view_winner'))
        self.assertFalse(self.ma.has_manage_permission(request))
        self.assertEqual(self.ma.get_actions(request), {})

    def test_manage_permission_does_not_allow_direct_edit(self):
        request = self.request(self.staff('view_winner', 'change_winner'))
        self.assertTrue(self.ma.has_manage_permission(request))
        self.assertFalse(self.ma.has_change_permission(request, self.winner))
        self.assertIn('publish_selected_winners', self.ma.get_actions(request))
        self.assertNotIn('perform_selected_replacement_draw', self.ma.get_actions(request))

    def test_replacement_requires_all_permissions(self):
        required = ('change_winner', 'change_contest', 'change_contestdraw', 'add_winner')
        for missing in required:
            with self.subTest(missing=missing):
                self.assertFalse(self.ma.has_replacement_permission(self.request(self.staff(*(p for p in required if p != missing)))))
        self.assertTrue(self.ma.has_replacement_permission(self.request(self.staff(*required))))

    @patch('contests.admin.publish_winner')
    def test_publication_requires_consent(self, service):
        response = self.ma.publish_selected_winners(self.request(data={'apply': '1'}), self.qs)
        self.assertIn('consent', response.context_data['form'].errors)
        service.assert_not_called()

    @patch('contests.admin.publish_winner')
    def test_publication_with_consent(self, service):
        with patch.object(self.ma, 'message_user'):
            self.ma.publish_selected_winners(self.request(data={'apply': '1', 'consent': 'on'}), self.qs)
        service.assert_called_once_with(winner_id=self.winner.pk, operator=self.operator)

    def test_reason_required_for_sensitive_actions(self):
        for action, service_name in (('unpublish_selected_winners', 'unpublish_winner'), ('disqualify_selected_winners', 'disqualify_winner')):
            with self.subTest(action=action), patch('contests.admin.' + service_name) as service:
                response = getattr(self.ma, action)(self.request(data={'apply': '1', 'reason': '   '}), self.qs)
                self.assertIn('reason', response.context_data['form'].errors)
                service.assert_not_called()

    @patch('contests.admin.disqualify_winner')
    def test_disqualification_delegates_reason(self, service):
        with patch.object(self.ma, 'message_user'):
            self.ma.disqualify_selected_winners(self.request(data={'apply': '1', 'reason': '  Invalid entry  '}), self.qs)
        service.assert_called_once_with(winner_id=self.winner.pk, operator=self.operator, reason='Invalid entry')

    @patch('contests.admin.perform_replacement_draw')
    def test_replacement_rejects_active_winner(self, service):
        with patch.object(self.ma, 'message_user'):
            self.ma.perform_selected_replacement_draw(self.request(data={'apply': '1', 'reason': 'Test'}), self.qs)
        service.assert_not_called()

    @patch('contests.admin.perform_replacement_draw')
    def test_replacement_requires_reason(self, service):
        self.qs.update(status=Winner.Status.DISQUALIFIED)
        response = self.ma.perform_selected_replacement_draw(self.request(data={'apply': '1'}), self.qs)
        self.assertIn('reason', response.context_data['form'].errors)
        service.assert_not_called()


class NotificationJobAdminTests(AdminTestCase):
    def setUp(self):
        self.ma = self.model_admin(ContestNotificationJob)
        self.job = create_notification_job(
            contest=self.completed, status=ContestNotificationJob.Status.FAILED,
            attempts=3, consecutive_failures=2, last_error='RuntimeError',
            started_at=timezone.now()-timedelta(minutes=5),
            next_attempt_at=timezone.now()+timedelta(hours=1),
            last_participation_id=10, processed_count=3, created_count=2, existing_count=1,
        )
        self.qs = ContestNotificationJob.objects.filter(pk=self.job.pk)

    def test_retry_requires_both_permissions(self):
        for permission in ('view_contestnotificationjob', 'change_contestnotificationjob'):
            self.assertFalse(self.ma.has_retry_permission(self.request(self.staff(permission))))
        self.assertTrue(self.ma.has_retry_permission(self.request(self.staff('view_contestnotificationjob', 'change_contestnotificationjob'))))

    def test_unauthorized_retry_rejected(self):
        with self.assertRaises(PermissionDenied):
            self.ma.retry_failed_jobs(self.request(self.staff('view_contestnotificationjob')), self.qs)

    def test_retry_preserves_progress_and_failure_history(self):
        before = timezone.now()
        with patch.object(self.ma, 'message_user'):
            self.ma.retry_failed_jobs(self.request(), self.qs)
        self.job.refresh_from_db()
        self.assertGreaterEqual(self.job.next_attempt_at, before)
        self.assertLessEqual(self.job.next_attempt_at, timezone.now())
        self.assertEqual(self.job.status, ContestNotificationJob.Status.FAILED)
        self.assertEqual(self.job.attempts, 3)
        self.assertEqual(self.job.consecutive_failures, 2)
        self.assertEqual(self.job.last_error, 'RuntimeError')
        self.assertEqual(self.job.last_participation_id, 10)
        self.assertEqual(self.job.processed_count, 3)
        self.assertEqual(self.job.created_count, 2)
        self.assertEqual(self.job.existing_count, 1)

    def test_select_across_rejected(self):
        previous = self.job.next_attempt_at
        with patch.object(self.ma, 'message_user'):
            self.ma.retry_failed_jobs(self.request(data={'select_across': '1'}), self.qs)
        self.job.refresh_from_db()
        self.assertEqual(self.job.next_attempt_at, previous)

    def test_pending_job_is_skipped(self):
        self.qs.update(status=ContestNotificationJob.Status.PENDING)
        previous = self.job.next_attempt_at
        with patch.object(self.ma, 'message_user'):
            self.ma.retry_failed_jobs(self.request(), self.qs)
        self.job.refresh_from_db()
        self.assertEqual(self.job.next_attempt_at, previous)

class ContestConfigurationAdminTests(AdminTestCase):

    def setUp(self):
        self.client.force_login(self.operator)

    def admin_url(self, model, action, obj=None):
        from django.urls import reverse

        name = (
            f'admin:contests_{model._meta.model_name}_{action}'
        )

        return reverse(
            name,
            args=[obj.pk] if obj is not None else None,
        )

    def prize_payload(self, contest):
        return {
            'contest': contest.pk,
            'name': 'Regression test prize',
            'description': 'Test prize description',
            'quantity': 1,
            'estimated_value': '30000.00',
            'display_order': 0,
            'sponsor': '',
            'translations-TOTAL_FORMS': 0,
            'translations-INITIAL_FORMS': 0,
            'translations-MIN_NUM_FORMS': 0,
            'translations-MAX_NUM_FORMS': 2,
            '_save': 'Save',
        }

    def question_payload(self, contest):
        return {
            'contest': contest.pk,
            'text': 'Regression test question?',
            'explanation': 'English explanation',
            'text_rw': 'Ikibazo cy ikizamini?',
            'explanation_rw': 'Ibisobanuro',
            'points': 1,
            'display_order': 0,
            'choices-TOTAL_FORMS': 2,
            'choices-INITIAL_FORMS': 0,
            'choices-MIN_NUM_FORMS': 0,
            'choices-MAX_NUM_FORMS': 1000,
            'choices-0-text': 'Correct answer',
            'choices-0-text_rw': 'Igisubizo cy ukuri',
            'choices-0-is_correct': 'on',
            'choices-0-display_order': 1,
            'choices-1-text': 'Incorrect answer',
            'choices-1-text_rw': 'Igisubizo kitari cyo',
            'choices-1-display_order': 2,
            '_save': 'Save',
        }

    def assert_rejected(self, response):
        self.assertIn(response.status_code, (200, 403))

        if response.status_code == 200:
            form = response.context['adminform'].form
            self.assertIn('contest', form.errors)

    # =====================================================
    # CREATE
    # =====================================================

    def test_create_prize_in_draft(self):
        response = self.client.post(
            self.admin_url(Prize, 'add'),
            self.prize_payload(self.draft),
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Prize.objects.filter(
                contest=self.draft,
                name='Regression test prize',
            ).exists()
        )

    def test_create_question_in_draft(self):
        response = self.client.post(
            self.admin_url(Question, 'add'),
            self.question_payload(self.draft),
        )

        self.assertEqual(response.status_code, 302)

        question = Question.objects.get(
            contest=self.draft,
            text='Regression test question?',
        )

        self.assertEqual(question.choices.count(), 2)
        self.assertEqual(
            question.choices.filter(is_correct=True).count(),
            1,
        )

        self.assertTrue(
            question.translations.filter(language='rw').exists()
        )

    def test_create_prize_in_non_draft_rejected(self):
        for contest in (self.published, self.completed):
            with self.subTest(status=contest.status):
                before = Prize.objects.count()

                response = self.client.post(
                    self.admin_url(Prize, 'add'),
                    self.prize_payload(contest),
                )

                self.assert_rejected(response)
                self.assertEqual(Prize.objects.count(), before)

    def test_create_question_in_non_draft_rejected(self):
        for contest in (self.published, self.completed):
            with self.subTest(status=contest.status):
                before = Question.objects.count()
                choices_before = Choice.objects.count()

                response = self.client.post(
                    self.admin_url(Question, 'add'),
                    self.question_payload(contest),
                )

                self.assert_rejected(response)
                self.assertEqual(Question.objects.count(), before)
                self.assertEqual(Choice.objects.count(), choices_before)

    # =====================================================
    # IMMUTABLE PARENT
    # =====================================================

    def test_prize_parent_is_readonly(self):
        prize = create_prize(contest=self.draft)

        fields = self.model_admin(Prize).get_readonly_fields(
            self.request(),
            prize,
        )

        self.assertIn('contest', fields)

    def test_question_parent_is_readonly(self):
        question = create_question(contest=self.draft)

        fields = self.model_admin(Question).get_readonly_fields(
            self.request(),
            question,
        )

        self.assertIn('contest', fields)

    def test_direct_prize_reassignment_rejected(self):
        prize = create_prize(contest=self.draft)

        for target in (create_contest(), self.published):
            with self.subTest(target=target.pk):
                prize.contest = target

                with self.assertRaises(PermissionDenied):
                    self.model_admin(Prize).save_model(
                        self.request(),
                        prize,
                        Mock(),
                        True,
                    )

                prize.refresh_from_db()
                self.assertEqual(prize.contest_id, self.draft.pk)

    def test_direct_question_reassignment_rejected(self):
        question = create_question(contest=self.draft)

        for target in (create_contest(), self.published):
            with self.subTest(target=target.pk):
                question.contest = target

                with self.assertRaises(PermissionDenied):
                    self.model_admin(Question).save_model(
                        self.request(),
                        question,
                        Mock(),
                        True,
                    )

                question.refresh_from_db()
                self.assertEqual(
                    question.contest_id,
                    self.draft.pk,
                )

    # =====================================================
    # STALE ADMIN FORMS
    # =====================================================

    def test_stale_prize_form_rejected(self):
        prize = create_prize(contest=self.draft)
        original_name = prize.name
        original_quantity = prize.quantity

        url = self.admin_url(Prize, 'change', prize)

        self.assertEqual(self.client.get(url).status_code, 200)

        Contest.objects.filter(pk=self.draft.pk).update(
            status=Contest.Status.PUBLISHED,
        )

        payload = self.prize_payload(self.draft)
        payload['name'] = 'Unauthorized prize modification'
        payload['quantity'] = 99

        response = self.client.post(url, payload)

        self.assertEqual(response.status_code, 403)

        prize.refresh_from_db()

        self.assertEqual(prize.name, original_name)
        self.assertEqual(prize.quantity, original_quantity)

    def test_stale_question_form_rejected(self):
        question = create_question(contest=self.draft)

        original_text = question.text
        original_points = question.points

        url = self.admin_url(Question, 'change', question)

        self.assertEqual(self.client.get(url).status_code, 200)

        Contest.objects.filter(pk=self.draft.pk).update(
            status=Contest.Status.PUBLISHED,
        )

        payload = self.question_payload(self.draft)
        payload['text'] = 'Unauthorized question modification'
        payload['points'] = 99

        response = self.client.post(url, payload)

        self.assertEqual(response.status_code, 403)

        question.refresh_from_db()

        self.assertEqual(question.text, original_text)
        self.assertEqual(question.points, original_points)
        self.assertFalse(question.choices.exists())

    # =====================================================
    # INLINE PROTECTION
    # =====================================================

    def test_published_question_formset_rejected(self):
        question = create_question(contest=self.published)

        form = Mock(instance=question)
        formset = Mock(model=Choice)

        with self.assertRaises(PermissionDenied):
            self.model_admin(Question).save_formset(
                self.request(),
                form,
                formset,
                True,
            )

        formset.save.assert_not_called()

    def test_published_prize_translation_formset_rejected(self):
        from contests.models import PrizeTranslation

        prize = create_prize(contest=self.published)

        form = Mock(instance=prize)
        formset = Mock(model=PrizeTranslation)

        with self.assertRaises(PermissionDenied):
            self.model_admin(Prize).save_formset(
                self.request(),
                form,
                formset,
                True,
            )

        formset.save.assert_not_called()

    # =====================================================
    # DELETE PROTECTION
    # =====================================================

    def test_published_prize_delete_post_rejected(self):
        prize = create_prize(contest=self.published)

        response = self.client.post(
            self.admin_url(Prize, 'delete', prize),
            {'post': 'yes'},
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            Prize.objects.filter(pk=prize.pk).exists()
        )

    def test_published_question_delete_post_rejected(self):
        question = create_question(contest=self.published)

        response = self.client.post(
            self.admin_url(Question, 'delete', question),
            {'post': 'yes'},
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            Question.objects.filter(pk=question.pk).exists()
        )

    def test_stale_prize_delete_rejected(self):
        prize = create_prize(contest=self.draft)

        Contest.objects.filter(pk=self.draft.pk).update(
            status=Contest.Status.PUBLISHED,
        )

        with self.assertRaises(PermissionDenied):
            self.model_admin(Prize).delete_model(
                self.request(),
                prize,
            )

        self.assertTrue(
            Prize.objects.filter(pk=prize.pk).exists()
        )

    def test_stale_question_delete_rejected(self):
        question = create_question(contest=self.draft)

        Contest.objects.filter(pk=self.draft.pk).update(
            status=Contest.Status.PUBLISHED,
        )

        with self.assertRaises(PermissionDenied):
            self.model_admin(Question).delete_model(
                self.request(),
                question,
            )

        self.assertTrue(
            Question.objects.filter(pk=question.pk).exists()
        )


class SponsorAdminTests(AdminTestCase):
    def setUp(self):
        self.sponsor = create_sponsor()
        self.ma = self.model_admin(Sponsor)
        self.client.force_login(self.operator)

    def save_fields(self, **changes):
        for field, value in changes.items():
            setattr(self.sponsor, field, value)
        self.ma.save_model(self.request(), self.sponsor,
                           Mock(changed_data=list(changes)), True)
        self.sponsor.refresh_from_db()

    def test_bulk_delete_disabled(self):
        self.assertNotIn('delete_selected', self.ma.get_actions(self.request()))

    def test_unreferenced_sponsor_can_be_deleted(self):
        pk = self.sponsor.pk
        self.assertTrue(self.ma.has_delete_permission(self.request(), self.sponsor))
        self.ma.delete_model(self.request(), self.sponsor)
        self.assertFalse(Sponsor.objects.filter(pk=pk).exists())

    def test_draft_identity_and_deactivation_allowed(self):
        create_contest_sponsor(contest=self.draft, sponsor=self.sponsor)
        self.save_fields(name='Updated sponsor', is_active=False)
        self.assertEqual(self.sponsor.name, 'Updated sponsor')
        self.assertFalse(self.sponsor.is_active)

    def test_historical_identity_readonly(self):
        create_contest_sponsor(contest=self.completed, sponsor=self.sponsor)
        fields = self.ma.get_readonly_fields(self.request(), self.sponsor)
        self.assertTrue({'name', 'slug', 'sponsor_type', 'gym', 'coach'}.issubset(fields))
        self.assertEqual(self.ma.get_prepopulated_fields(self.request(), self.sponsor), {})

    def test_historical_identity_changes_rejected(self):
        create_contest_sponsor(contest=self.published, sponsor=self.sponsor)
        for field, value in {'name': 'Changed name', 'slug': 'changed-slug',
                             'sponsor_type': Sponsor.SponsorType.OTHER}.items():
            with self.subTest(field=field):
                original = getattr(self.sponsor, field)
                with self.assertRaises(PermissionDenied):
                    self.save_fields(**{field: value})
                self.sponsor.refresh_from_db()
                self.assertEqual(getattr(self.sponsor, field), original)

    def test_contact_and_brand_updates_allowed(self):
        create_contest_sponsor(contest=self.published, sponsor=self.sponsor)
        self.save_fields(email='partner@example.com', phone='123456789',
                         website='https://example.com', description='Updated description',
                         contact_person='Partner contact')
        self.assertEqual(self.sponsor.email, 'partner@example.com')
        self.assertEqual(self.sponsor.phone, '123456789')
        self.assertEqual(self.sponsor.website, 'https://example.com')
        self.assertEqual(self.sponsor.description, 'Updated description')
        self.assertEqual(self.sponsor.contact_person, 'Partner contact')

    def test_unfinished_contest_blocks_deactivation(self):
        for contest in (self.published, self.completed):
            with self.subTest(status=contest.status):
                link = create_contest_sponsor(contest=contest, sponsor=self.sponsor)
                self.assertIn('is_active', self.ma.get_readonly_fields(self.request(), self.sponsor))
                with self.assertRaises(PermissionDenied):
                    self.save_fields(is_active=False)
                self.sponsor.refresh_from_db()
                self.assertTrue(self.sponsor.is_active)
                link.delete()

    def test_finalized_contest_allows_deactivation(self):
        create_contest_sponsor(contest=self.completed, sponsor=self.sponsor)
        Contest.objects.filter(pk=self.completed.pk).update(results_finalized_at=timezone.now())
        self.save_fields(is_active=False)
        self.assertFalse(self.sponsor.is_active)

    def test_canceled_contest_allows_deactivation(self):
        create_contest_sponsor(contest=self.published, sponsor=self.sponsor)
        Contest.objects.filter(pk=self.published.pk).update(status=Contest.Status.CANCELED)
        self.save_fields(is_active=False)
        self.assertFalse(self.sponsor.is_active)

    def test_reactivation_allowed(self):
        create_contest_sponsor(contest=self.published, sponsor=self.sponsor)
        Sponsor.objects.filter(pk=self.sponsor.pk).update(is_active=False)
        self.sponsor.refresh_from_db()
        self.save_fields(is_active=True)
        self.assertTrue(self.sponsor.is_active)

    def test_referenced_sponsor_cannot_be_deleted(self):
        create_contest_sponsor(contest=self.draft, sponsor=self.sponsor)
        self.assertFalse(self.ma.has_delete_permission(self.request(), self.sponsor))
        with self.assertRaises(PermissionDenied):
            self.ma.delete_model(self.request(), self.sponsor)
        self.assertTrue(Sponsor.objects.filter(pk=self.sponsor.pk).exists())

    def test_event_only_reference_protects_sponsor(self):
        from django.db.models.deletion import ProtectedError
        event = ContestEvent.objects.create(contest=self.published, sponsor=self.sponsor,
                                            event_type=ContestEvent.EventType.SPONSOR_CLICK)
        self.assertFalse(self.ma.has_delete_permission(self.request(), self.sponsor))
        with self.assertRaises(ProtectedError):
            self.sponsor.delete()
        event.refresh_from_db()
        self.assertEqual(event.sponsor_id, self.sponsor.pk)

    def test_prize_only_reference_protects_sponsor(self):
        create_prize(contest=self.published, sponsor=self.sponsor)
        self.assertFalse(self.ma.has_delete_permission(self.request(), self.sponsor))
        with self.assertRaises(PermissionDenied):
            self.save_fields(is_active=False)
        self.sponsor.refresh_from_db()
        self.assertTrue(self.sponsor.is_active)

    def test_stale_form_cannot_change_identity_or_deactivate(self):
        from django.urls import reverse
        create_contest_sponsor(contest=self.draft, sponsor=self.sponsor)
        url = reverse('admin:contests_sponsor_change', args=[self.sponsor.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        original_name = self.sponsor.name
        original_slug = self.sponsor.slug
        Contest.objects.filter(pk=self.draft.pk).update(status=Contest.Status.PUBLISHED)
        response = self.client.post(url, {
            'name': 'Forged name', 'slug': 'forged-slug',
            'sponsor_type': self.sponsor.sponsor_type,
            'description': 'Allowed update', '_save': 'Save',
        })
        self.assertIn(response.status_code, (302, 403))
        self.sponsor.refresh_from_db()
        self.assertEqual(self.sponsor.name, original_name)
        self.assertEqual(self.sponsor.slug, original_slug)
        self.assertTrue(self.sponsor.is_active)
        if response.status_code == 302:
            self.assertEqual(self.sponsor.description, 'Allowed update')

# =========================================================
# CONTEST CANCELLATION ADMIN
# =========================================================

class ContestCancellationAdminTests(AdminTestCase):

    def setUp(self):
        self.ma = self.model_admin(Contest)
        self.qs = Contest.objects.filter(
            pk=self.published.pk,
        )

    def apply_cancellation(self, queryset=None, **overrides):
        data = {
            'apply': '1',
            'confirm': 'on',
            'reason': 'Administrative cancellation',
        }

        data.update(overrides)

        if queryset is None:
            queryset = self.qs

        with patch.object(self.ma, 'message_user'):
            return self.ma.cancel_selected_contests(
                self.request(data=data),
                queryset,
            )

    # =====================================================
    # PERMISSIONS
    # =====================================================

    def test_superuser_can_cancel(self):
        self.assertTrue(
            self.ma.has_cancel_permission(self.request())
        )

        self.assertIn(
            'cancel_selected_contests',
            self.ma.get_actions(self.request()),
        )

    def test_cancellation_requires_both_permissions(self):
        for permission in (
            'change_contest',
            'cancel_contest',
        ):
            with self.subTest(permission=permission):
                request = self.request(
                    self.staff(permission)
                )

                self.assertFalse(
                    self.ma.has_cancel_permission(request)
                )

                self.assertNotIn(
                    'cancel_selected_contests',
                    self.ma.get_actions(request),
                )

        request = self.request(
            self.staff(
                'change_contest',
                'cancel_contest',
            )
        )

        self.assertTrue(
            self.ma.has_cancel_permission(request)
        )

        self.assertIn(
            'cancel_selected_contests',
            self.ma.get_actions(request),
        )

    def test_unauthorized_cancellation_is_rejected(self):
        for user in (
            create_user(),
            self.staff('change_contest'),
            self.staff('cancel_contest'),
        ):
            with self.subTest(user=user.pk):
                with self.assertRaises(PermissionDenied):
                    self.ma.cancel_selected_contests(
                        self.request(
                            user=user,
                            data={
                                'apply': '1',
                                'confirm': 'on',
                                'reason': 'Unauthorized',
                            },
                        ),
                        self.qs,
                    )

        self.published.refresh_from_db()

        self.assertEqual(
            self.published.status,
            Contest.Status.PUBLISHED,
        )

    def test_inactive_admin_cannot_cancel(self):
        self.operator.is_active = False

        self.assertFalse(
            self.ma.has_cancel_permission(self.request())
        )

    # =====================================================
    # SELECTION PROTECTION
    # =====================================================

    @patch('contests.admin.cancel_contest')
    def test_multiple_contests_are_rejected(self, service):
        queryset = Contest.objects.filter(
            pk__in=[
                self.draft.pk,
                self.published.pk,
            ],
        )

        self.apply_cancellation(queryset=queryset)

        service.assert_not_called()

    @patch('contests.admin.cancel_contest')
    def test_empty_selection_is_rejected(self, service):
        self.apply_cancellation(
            queryset=Contest.objects.none(),
        )

        service.assert_not_called()

    @patch('contests.admin.cancel_contest')
    def test_select_across_is_rejected(self, service):
        self.apply_cancellation(select_across='1')

        service.assert_not_called()

    # =====================================================
    # CONFIRMATION FORM
    # =====================================================

    @patch('contests.admin.cancel_contest')
    def test_confirmation_form_is_displayed(self, service):
        response = self.ma.cancel_selected_contests(
            self.request(),
            self.qs,
        )

        self.assertEqual(
            response.template_name,
            'admin/contests/contest/confirm_cancellation.html',
        )

        self.assertEqual(
            response.context_data['contest'].pk,
            self.published.pk,
        )

        form = response.context_data['form']

        self.assertFalse(form.is_bound)
        self.assertIn('confirm', form.fields)
        self.assertIn('reason', form.fields)

        service.assert_not_called()

    @patch('contests.admin.cancel_contest')
    def test_confirmation_is_required(self, service):
        response = self.apply_cancellation(confirm='')

        self.assertIn(
            'confirm',
            response.context_data['form'].errors,
        )

        service.assert_not_called()

    @patch('contests.admin.cancel_contest')
    def test_reason_is_required(self, service):
        for reason in ('', '   '):
            with self.subTest(reason=reason):
                response = self.apply_cancellation(
                    reason=reason,
                )

                self.assertIn(
                    'reason',
                    response.context_data['form'].errors,
                )

        service.assert_not_called()

    @patch('contests.admin.cancel_contest')
    def test_reason_maximum_length(self, service):
        response = self.apply_cancellation(
            reason='x' * 2001,
        )

        self.assertIn(
            'reason',
            response.context_data['form'].errors,
        )

        service.assert_not_called()

    # =====================================================
    # CANCELLATION EXECUTION
    # =====================================================

    def test_cancellation_delegates_to_service(self):
        from contests.services.cancellation import (
            cancel_contest,
        )

        with patch(
            'contests.admin.cancel_contest',
            wraps=cancel_contest,
        ) as service:

            self.apply_cancellation(
                reason='  Operational issue  ',
            )

        service.assert_called_once_with(
            contest_id=self.published.pk,
            operator=self.operator,
            reason='Operational issue',
        )

        self.published.refresh_from_db()

        self.assertEqual(
            self.published.status,
            Contest.Status.CANCELED,
        )

    def test_cancellation_preserves_participation(self):
        from .factories import (
            create_eligible_participation,
        )

        participation = create_eligible_participation(
            contest=self.published,
        )

        original_score = participation.score
        original_user_id = participation.user_id
        original_eligibility = participation.is_eligible

        self.apply_cancellation()

        participation.refresh_from_db()

        self.assertEqual(
            participation.score,
            original_score,
        )

        self.assertEqual(
            participation.user_id,
            original_user_id,
        )

        self.assertEqual(
            participation.is_eligible,
            original_eligibility,
        )

        self.assertEqual(
            participation.contest_id,
            self.published.pk,
        )

    def test_cancellation_creates_notification_job(self):
        self.apply_cancellation()

        job = ContestNotificationJob.objects.get(
            contest=self.published,
            job_type=(
                ContestNotificationJob.JobType.CANCELLATION
            ),
        )

        self.assertEqual(
            job.status,
            ContestNotificationJob.Status.PENDING,
        )

        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.processed_count, 0)

    def test_cancellation_records_audit_information(self):
        from django.contrib.admin.models import LogEntry

        before = timezone.now()

        self.apply_cancellation(
            reason='Internal administrative reason',
        )

        self.published.refresh_from_db()

        self.assertEqual(
            self.published.canceled_by_id,
            self.operator.pk,
        )

        self.assertEqual(
            self.published.cancellation_reason,
            'Internal administrative reason',
        )

        self.assertGreaterEqual(
            self.published.canceled_at,
            before,
        )

        entry = LogEntry.objects.get(
            user=self.operator,
            content_type__app_label='contests',
            content_type__model='contest',
            object_id=str(self.published.pk),
        )

        self.assertTrue(entry.is_change())

        self.assertIn(
            'Contest canceled.',
            entry.change_message,
        )

        self.assertNotIn(
            'Internal administrative reason',
            entry.change_message,
        )

    def test_cancellation_removes_featured_status(self):
        self.qs.update(is_featured=True)

        self.apply_cancellation()

        self.published.refresh_from_db()

        self.assertFalse(
            self.published.is_featured,
        )

    # =====================================================
    # INVALID CONTEST STATES
    # =====================================================

    @patch('contests.admin.cancel_contest')
    def test_completed_contest_cannot_be_canceled(
        self,
        service,
    ):
        self.apply_cancellation(
            queryset=Contest.objects.filter(
                pk=self.completed.pk,
            ),
        )

        service.assert_not_called()

        self.completed.refresh_from_db()

        self.assertEqual(
            self.completed.status,
            Contest.Status.COMPLETED,
        )

    @patch('contests.admin.cancel_contest')
    def test_finalized_contest_cannot_be_canceled(
        self,
        service,
    ):
        from .factories import create_finalized_contest

        contest = create_finalized_contest()

        self.apply_cancellation(
            queryset=Contest.objects.filter(
                pk=contest.pk,
            ),
        )

        service.assert_not_called()

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.COMPLETED,
        )

        self.assertIsNotNone(
            contest.results_finalized_at,
        )

    @patch('contests.admin.cancel_contest')
    def test_existing_draw_prevents_cancellation(
        self,
        service,
    ):
        from .factories import create_closed_contest

        contest = create_closed_contest()

        create_draw(contest=contest)

        self.apply_cancellation(
            queryset=Contest.objects.filter(
                pk=contest.pk,
            ),
        )

        service.assert_not_called()

        contest.refresh_from_db()

        self.assertEqual(
            contest.status,
            Contest.Status.CLOSED,
        )

    def test_repeated_cancellation_preserves_audit(self):
        self.apply_cancellation(reason='Original reason')

        self.published.refresh_from_db()

        original_date = self.published.canceled_at
        original_operator = self.published.canceled_by_id

        with patch(
            'contests.admin.cancel_contest',
        ) as service:

            self.apply_cancellation(
                reason='Replacement reason',
            )

            service.assert_not_called()

        self.published.refresh_from_db()

        self.assertEqual(
            self.published.canceled_at,
            original_date,
        )

        self.assertEqual(
            self.published.canceled_by_id,
            original_operator,
        )

        self.assertEqual(
            self.published.cancellation_reason,
            'Original reason',
        )

        self.assertEqual(
            ContestNotificationJob.objects.filter(
                contest=self.published,
                job_type=(
                    ContestNotificationJob.JobType.CANCELLATION
                ),
            ).count(),
            1,
        )

    # =====================================================
    # CANCELED CONTEST PROTECTION
    # =====================================================

    def test_cancellation_metadata_is_readonly(self):
        self.apply_cancellation()

        self.published.refresh_from_db()

        fields = self.ma.get_readonly_fields(
            self.request(),
            self.published,
        )

        self.assertTrue(
            {
                'status',
                'canceled_at',
                'canceled_by',
                'cancellation_reason',
                'is_featured',
            }.issubset(fields)
        )

        self.assertNotIn('cover_image', fields)

    def test_canceled_contest_cannot_be_republished(self):
        self.apply_cancellation()

        with patch.object(self.ma, 'message_user'):
            self.ma.publish_selected_contests(
                self.request(),
                self.qs,
            )

        self.published.refresh_from_db()

        self.assertEqual(
            self.published.status,
            Contest.Status.CANCELED,
        )

    def test_canceled_contest_cannot_be_deleted(self):
        self.apply_cancellation()

        self.published.refresh_from_db()

        self.assertFalse(
            self.ma.has_delete_permission(
                self.request(),
                self.published,
            )
        )

    def test_stale_form_cannot_feature_canceled_contest(self):
        stale = Contest.objects.get(
            pk=self.published.pk,
        )

        original_title = stale.title

        self.apply_cancellation()

        stale.title = 'Unauthorized title'
        stale.is_featured = True
        stale.status = Contest.Status.PUBLISHED

        self.ma.save_model(
            self.request(),
            stale,
            Mock(
                changed_data=[
                    'title',
                    'is_featured',
                    'status',
                ],
            ),
            True,
        )

        stale.refresh_from_db()

        self.assertEqual(
            stale.status,
            Contest.Status.CANCELED,
        )

        self.assertEqual(
            stale.title,
            original_title,
        )

        self.assertFalse(stale.is_featured)

    def test_canceled_job_cannot_be_retried(self):
        job = create_notification_job(
            contest=self.published,
            status=ContestNotificationJob.Status.FAILED,
            attempts=2,
            consecutive_failures=1,
            started_at=timezone.now()-timedelta(minutes=5),
            next_attempt_at=timezone.now()+timedelta(hours=1),
        )

        self.apply_cancellation()

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            ContestNotificationJob.Status.CANCELED,
        )

        previous = job.next_attempt_at

        job_admin = self.model_admin(
            ContestNotificationJob,
        )

        with patch.object(job_admin, 'message_user'):
            job_admin.retry_failed_jobs(
                self.request(),
                ContestNotificationJob.objects.filter(
                    pk=job.pk,
                ),
            )

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            ContestNotificationJob.Status.CANCELED,
        )

        self.assertEqual(job.next_attempt_at, previous)
        self.assertEqual(job.attempts, 2)

    # =====================================================
    # REAL ADMIN HTTP REQUESTS
    # =====================================================

    def test_admin_http_cancellation_workflow(self):
        from django.contrib.admin.helpers import (
            ACTION_CHECKBOX_NAME,
        )
        from django.urls import reverse

        self.client.force_login(self.operator)

        url = reverse(
            'admin:contests_contest_changelist',
        )

        payload = {
            'action': 'cancel_selected_contests',
            ACTION_CHECKBOX_NAME: str(self.published.pk),
            'select_across': '0',
        }

        response = self.client.post(
            url,
            {
                **payload,
                'index': '0',
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertTemplateUsed(
            response,
            'admin/contests/contest/confirm_cancellation.html',
        )

        self.published.refresh_from_db()

        self.assertEqual(
            self.published.status,
            Contest.Status.PUBLISHED,
        )

        response = self.client.post(
            url,
            {
                **payload,
                'apply': 'Cancel contest',
                'confirm': 'on',
                'reason': 'HTTP cancellation test',
            },
        )

        self.assertEqual(response.status_code, 302)

        self.published.refresh_from_db()

        self.assertEqual(
            self.published.status,
            Contest.Status.CANCELED,
        )

        self.assertEqual(
            self.published.cancellation_reason,
            'HTTP cancellation test',
        )
