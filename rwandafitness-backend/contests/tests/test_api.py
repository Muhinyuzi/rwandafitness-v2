from datetime import timedelta
from uuid import uuid4

from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from contests.models import Contest, ContestEvent, Participation, Winner
from contests.services.cancellation import cancel_contest
from .factories import (
    create_user, create_staff, create_admin, create_quiz,
    create_contest, create_open_contest, create_upcoming_contest,
    create_expired_contest, create_closed_contest, create_completed_contest,
    create_contest_translation, create_eligible_participation,
    create_ineligible_participation, create_draw, create_winner,
    create_published_winner, create_prize, create_contest_sponsor,
)


@override_settings(CONTESTS_AUTOMATION_ENABLED=False, NEWSLETTER_SENDING_ENABLED=False,
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                   CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'contest-api-tests'}})
class ContestAPITests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = create_user()
        self.quiz = create_quiz()
        self.contest = self.quiz['contest']

    def url(self, name, contest=None):
        kwargs = {'slug': contest.slug} if contest is not None else None
        return reverse(f'contests:{name}', kwargs=kwargs)

    def authenticate(self, user=None):
        token, _ = Token.objects.get_or_create(user=user or self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def rows(self, response):
        self.assertEqual(response.status_code, 200, response.data)
        return response.data['results'] if isinstance(response.data, dict) else response.data

    def payload(self):
        return {'accepted_rules': True, 'answers': [
            {'question_id': q.pk, 'choice_id': c.pk}
            for q, c in zip(self.quiz['questions'], self.quiz['correct_choices'])
        ]}

    def submit(self, payload=None, contest=None):
        return self.client.post(self.url('contest-submit', contest or self.contest),
                                self.payload() if payload is None else payload, format='json')

    def personal(self, contest=None):
        response = self.client.get(self.url('my-participation-status', contest or self.contest))
        self.assertEqual(response.status_code, 200, response.data)
        return response.data['participation']

    def assert_private(self, response):
        for directive in ('private', 'no-store', 'no-cache', 'max-age=0', 'must-revalidate'):
            self.assertIn(directive, response['Cache-Control'])
        self.assertIn('authorization', response['Vary'].lower())

    def test_public_list_visibility(self):
        visible = [self.contest, create_closed_contest(), create_completed_contest(), create_upcoming_contest()]
        create_contest()
        create_contest(status=Contest.Status.CANCELED)
        rows = self.rows(self.client.get(self.url('contest-list')))
        self.assertEqual({r['id'] for r in rows}, {c.pk for c in visible})

    def test_current_list(self):
        create_upcoming_contest()
        create_expired_contest()
        create_closed_contest()
        create_completed_contest()
        self.assertEqual([r['id'] for r in self.rows(self.client.get(self.url('contest-current')))], [self.contest.pk])

    def test_featured_first(self):
        featured = create_open_contest(is_featured=True)
        self.assertEqual(self.rows(self.client.get(self.url('contest-list')))[0]['id'], featured.pk)

    def test_detail_hidden_statuses(self):
        for state in (Contest.Status.DRAFT, Contest.Status.CANCELED):
            with self.subTest(state=state):
                c = create_contest(status=state)
                self.assertEqual(self.client.get(self.url('contest-detail', c)).status_code, 404)

    def test_detail_no_correct_answers(self):
        response = self.client.get(self.url('contest-detail', self.contest))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['questions']), len(self.quiz['questions']))
        for question in response.data['questions']:
            self.assertEqual(set(question), {'id', 'text', 'image', 'points', 'display_order', 'choices'})
            for choice in question['choices']:
                self.assertEqual(set(choice), {'id', 'text', 'display_order'})

    def test_translation_and_fallback(self):
        create_contest_translation(contest=self.contest, language='rw', title='Irushanwa')
        url = self.url('contest-detail', self.contest)
        self.assertEqual(self.client.get(url, {'lang': 'rw'}).data['title'], 'Irushanwa')
        en = self.client.get(url, {'lang': 'en'}).data['title']
        self.assertEqual(self.client.get(url, {'lang': 'fr'}).data['title'], en)
        other = create_open_contest()
        self.assertEqual(self.client.get(self.url('contest-detail', other), {'lang': 'rw'}).data['title'], other.title)

    def test_private_endpoints_require_authentication(self):
        for name, contest in [('my-participation-list', None), ('my-participation-status', self.contest), ('contest-statistics', self.contest)]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(self.url(name, contest)).status_code, 401)
        self.assertEqual(self.submit().status_code, 401)

    def test_submission_success_and_confidentiality(self):
        self.authenticate()
        response = self.submit()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.data), {'id', 'contest_slug', 'accepted_rules', 'submitted_at', 'message'})
        self.assert_private(response)
        p = Participation.objects.get(contest=self.contest, user=self.user)
        self.assertTrue(p.is_eligible)
        self.assertEqual(p.score, p.maximum_score)
        self.assertEqual(ContestEvent.objects.filter(contest=self.contest, event_type='submit').count(), 1)

    def test_duplicate_submission(self):
        self.authenticate()
        self.assertEqual(self.submit().status_code, 201)
        response = self.submit()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data['code'], 'already_participated')
        self.assertEqual(Participation.objects.filter(contest=self.contest).count(), 1)

    def test_invalid_submission_payloads(self):
        self.authenticate()
        for payload in ({}, {'accepted_rules': False, 'answers': self.payload()['answers']},
                        {'accepted_rules': True, 'answers': []},
                        {'accepted_rules': True, 'answers': [self.payload()['answers'][0]] * 2},
                        {'accepted_rules': True, 'answers': [{'question_id': 0, 'choice_id': 1}]},
                        {'accepted_rules': True, 'answers': self.payload()['answers'][:-1]}):
            with self.subTest(payload=payload):
                self.assertEqual(self.submit(payload).status_code, 400)
                self.assertFalse(Participation.objects.filter(contest=self.contest).exists())

    def test_foreign_choice_rejected(self):
        self.authenticate()
        other = create_quiz()
        payload = self.payload()
        payload['answers'][0]['choice_id'] = other['correct_choices'][0].pk
        self.assertEqual(self.submit(payload).status_code, 400)
        self.assertFalse(Participation.objects.filter(contest=self.contest).exists())

    def test_unavailable_submission(self):
        self.authenticate()
        for contest, expected in [(create_upcoming_contest(), 409), (create_expired_contest(), 409),
                                  (create_closed_contest(), 409), (create_completed_contest(), 409),
                                  (create_contest(), 404), (create_contest(status=Contest.Status.CANCELED), 404)]:
            with self.subTest(contest=contest.pk):
                self.assertEqual(self.submit(contest=contest).status_code, expected)

    def test_personal_isolation(self):
        own = create_eligible_participation(contest=self.contest, user=self.user)
        other = create_eligible_participation(contest=self.contest)
        self.authenticate()
        response = self.client.get(self.url('my-participation-list'))
        self.assertEqual([r['id'] for r in self.rows(response)], [own.pk])
        self.assert_private(response)
        self.assertNotEqual(self.personal()['id'], other.pk)

    def test_no_participation(self):
        create_eligible_participation(contest=self.contest)
        self.authenticate()
        response = self.client.get(self.url('my-participation-status', self.contest))
        self.assertEqual(response.data, {'has_participated': False, 'participation': None})
        self.assert_private(response)

    def test_scores_hidden_until_closed(self):
        self.authenticate()
        for contest in (self.contest, create_expired_contest(), create_contest(status=Contest.Status.CANCELED)):
            create_eligible_participation(contest=contest, user=self.user)
            with self.subTest(contest=contest.pk):
                data = self.personal(contest)
                self.assertFalse(data['results_available'])
                for field in ('score', 'score_percentage', 'is_eligible', 'has_won', 'winner'):
                    self.assertIsNone(data[field])

    def test_closed_score_visible(self):
        contest = create_closed_contest()
        p = create_eligible_participation(contest=contest, user=self.user)
        self.authenticate()
        data = self.personal(contest)
        self.assertTrue(data['results_available'])
        self.assertEqual(data['score'], p.score)
        self.assertEqual(data['score_percentage'], format(p.score_percentage, '.2f'))
        self.assertTrue(data['is_eligible'])
        self.assertIsNone(data['has_won'])

    def test_ineligible_result(self):
        contest = create_closed_contest()
        create_ineligible_participation(contest=contest, user=self.user)
        self.authenticate()
        self.assertIs(self.personal(contest)['has_won'], False)

    def test_canceled_contest_private_history_only(self):
        contest = create_contest(status=Contest.Status.CANCELED)
        create_eligible_participation(contest=contest, user=self.user)
        self.authenticate()
        self.assertIsNotNone(self.personal(contest))
        self.authenticate(create_user())
        self.assertEqual(self.client.get(self.url('my-participation-status', contest)).status_code, 404)

    def test_unpublished_winner_hidden(self):
        contest = create_completed_contest()
        p = create_eligible_participation(contest=contest, user=self.user)
        create_winner(draw=create_draw(contest=contest), participation=p, status=Winner.Status.CONFIRMED)
        self.authenticate()
        data = self.personal(contest)
        self.assertTrue(data['draw_completed'])
        self.assertIsNone(data['has_won'])
        self.assertIsNone(data['winner'])
        self.assertEqual(self.client.get(self.url('contest-winners', contest)).data['winners'], [])

    def test_published_winner_and_disqualification(self):
        contest = create_completed_contest()
        self.user.full_name = 'Eric Mukamana'
        self.user.save(update_fields=['full_name'])
        p = create_eligible_participation(contest=contest, user=self.user)
        winner = create_published_winner(draw=create_draw(contest=contest), participation=p)
        response = self.client.get(self.url('contest-winners', contest))
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response['Cache-Control'])
        row = response.data['winners'][0]
        self.assertEqual(row['winner_name'], 'Eric M.')
        self.assertEqual(set(row), {'id', 'winner_name', 'prize', 'is_delivered', 'published_at'})
        self.authenticate()
        self.assertTrue(self.personal(contest)['has_won'])
        winner.status = Winner.Status.DISQUALIFIED
        winner.is_published = False
        winner.published_at = None
        winner.save(update_fields=['status', 'is_published', 'published_at'])
        self.assertEqual(self.client.get(self.url('contest-winners', contest)).data['winners'], [])
        self.assertIsNone(self.personal(contest)['winner'])

    def test_finalized_nonwinner(self):
        contest = create_completed_contest()
        create_draw(contest=contest)
        create_eligible_participation(contest=contest, user=self.user)
        self.authenticate()
        self.assertIsNone(self.personal(contest)['has_won'])
        contest.results_finalized_at = timezone.now()
        contest.save(update_fields=['results_finalized_at'])
        data = self.personal(contest)
        self.assertTrue(data['results_are_finalized'])
        self.assertIs(data['has_won'], False)

    def event(self, data, contest=None):
        return self.client.post(self.url('contest-events', contest or self.contest), data, format='json')

    def test_anonymous_view_deduplication(self):
        data = {'event_type': 'view', 'visitor_id': str(uuid4())}
        self.assertEqual(self.event(data).status_code, 201)
        self.assertEqual(self.event(data).status_code, 200)
        self.assertEqual(ContestEvent.objects.filter(contest=self.contest, event_type='view').count(), 1)
        data['visitor_id'] = str(uuid4())
        self.assertEqual(self.event(data).status_code, 201)

    def test_invalid_events(self):
        for data in ({'event_type': 'view'}, {'event_type': 'view', 'visitor_id': 'invalid'},
                     {'event_type': 'submit', 'visitor_id': str(uuid4())},
                     {'event_type': 'sponsor_click', 'visitor_id': str(uuid4())},
                     {'event_type': 'share', 'visitor_id': str(uuid4()), 'sponsor_id': 1}):
            with self.subTest(data=data):
                self.assertEqual(self.event(data).status_code, 400)
        self.assertFalse(ContestEvent.objects.filter(contest=self.contest).exists())

    def test_authenticated_event(self):
        self.authenticate()
        response = self.event({'event_type': 'view'})
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.data), {'event_type', 'created_at'})
        self.assertEqual(ContestEvent.objects.get(contest=self.contest).user_id, self.user.pk)

    def test_start_closed_contest_rejected(self):
        response = self.event({'event_type': 'start', 'visitor_id': str(uuid4())}, create_closed_contest())
        self.assertEqual(response.status_code, 409, response.data)

    def test_event_throttle(self):
        self.authenticate()
        for _ in range(60):
            self.assertIn(self.event({'event_type': 'view'}).status_code, (200, 201))
        self.assertEqual(self.event({'event_type': 'view'}).status_code, 429)

    def test_statistics_permission_matrix(self):
        url = self.url('contest-statistics', self.contest)
        self.authenticate()
        self.assertEqual(self.client.get(url).status_code, 403)
        staff = create_staff()
        self.authenticate(staff)
        self.assertEqual(self.client.get(url).status_code, 403)
        codes = ['view_contest', 'view_contestevent', 'view_participation', 'view_winner']
        for code in codes[:-1]:
            staff.user_permissions.add(Permission.objects.get(content_type__app_label='contests', codename=code))
        self.assertEqual(self.client.get(url).status_code, 403)
        staff.user_permissions.add(Permission.objects.get(content_type__app_label='contests', codename=codes[-1]))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assert_private(response)
        self.assertEqual(set(response.data), {'contest', 'marketing', 'participation', 'prizes', 'conversion', 'sponsors'})

    def test_superuser_statistics(self):
        self.authenticate(create_admin())
        self.assertEqual(self.client.get(self.url('contest-statistics', self.contest)).status_code, 200)

    def assert_questions_hidden(self, contest):
        response = self.client.get(
            self.url('contest-detail', contest)
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data['is_open'])
        self.assertEqual(response.data['questions'], [])

        # Promotional information must remain available.
        self.assertEqual(
            response.data['questions_count'],
            len(self.quiz['questions']),
        )
        self.assertEqual(
            response.data['maximum_score'],
            self.quiz['maximum_score'],
        )

    def test_upcoming_contest_questions_hidden(self):
        from datetime import timedelta

        now = timezone.now()

        self.contest.starts_at = now + timedelta(days=1)
        self.contest.ends_at = now + timedelta(days=7)
        self.contest.draw_at = now + timedelta(days=8)

        self.contest.save(
            update_fields=['starts_at', 'ends_at', 'draw_at']
        )

        self.assert_questions_hidden(self.contest)

    def test_authenticated_user_cannot_preview_questions(self):
        self.authenticate()

        self.test_upcoming_contest_questions_hidden()

    def test_expired_contest_questions_hidden(self):
        from datetime import timedelta

        now = timezone.now()

        self.contest.starts_at = now - timedelta(days=7)
        self.contest.ends_at = now - timedelta(days=1)
        self.contest.draw_at = now + timedelta(days=1)

        self.contest.save(
            update_fields=['starts_at', 'ends_at', 'draw_at']
        )

        self.assert_questions_hidden(self.contest)

    def test_closed_contest_questions_hidden(self):
        from datetime import timedelta

        now = timezone.now()

        self.contest.starts_at = now - timedelta(days=7)
        self.contest.ends_at = now - timedelta(days=1)
        self.contest.draw_at = now
        self.contest.status = Contest.Status.CLOSED

        self.contest.save(
            update_fields=[
                'starts_at',
                'ends_at',
                'draw_at',
                'status',
            ]
        )

        self.assert_questions_hidden(self.contest)

    def test_completed_contest_questions_hidden(self):
        from datetime import timedelta

        now = timezone.now()

        self.contest.starts_at = now - timedelta(days=7)
        self.contest.ends_at = now - timedelta(days=2)
        self.contest.draw_at = now - timedelta(days=1)
        self.contest.status = Contest.Status.COMPLETED

        self.contest.save(
            update_fields=[
                'starts_at',
                'ends_at',
                'draw_at',
                'status',
            ]
        )

        self.assert_questions_hidden(self.contest)

    def test_authenticated_user_can_view_open_questions(self):
        self.authenticate()

        response = self.client.get(
            self.url('contest-detail', self.contest)
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['is_open'])

        self.assertEqual(
            len(response.data['questions']),
            len(self.quiz['questions']),
        )

        for question in response.data['questions']:
            self.assertNotIn('explanation', question)

            for choice in question['choices']:
                self.assertNotIn('is_correct', choice)

    def test_public_endpoints_cache_protection(self):
        endpoints = (
            ('contest-list', None),
            ('contest-current', None),
            ('contest-detail', self.contest),
            ('contest-winners', self.contest),
            ('official-winners-list', None),
        )

        for name, contest in endpoints:
            with self.subTest(endpoint=name):
                response = self.client.get(
                    self.url(name, contest)
                )

                self.assertEqual(response.status_code, 200)

                for directive in (
                    'no-store',
                    'no-cache',
                    'max-age=0',
                    'must-revalidate',
                ):
                    self.assertIn(
                        directive,
                        response['Cache-Control'],
                    )

    def test_contest_detail_not_found_cache_protection(self):
        contest = create_contest()

        response = self.client.get(
            self.url('contest-detail', contest)
        )

        self.assertEqual(response.status_code, 404)
        self.assertIn('no-store', response['Cache-Control'])

    # =====================================================
    # STRICT INPUT VALIDATION
    # =====================================================

    def assert_invalid_submission(self, payload):
        response = self.submit(payload)

        self.assertEqual(
            response.status_code,
            400,
            response.data,
        )

        self.assertFalse(
            Participation.objects.filter(
                contest=self.contest,
            ).exists()
        )

        self.assertFalse(
            ContestEvent.objects.filter(
                contest=self.contest,
                event_type='submit',
            ).exists()
        )

    def test_strict_accepted_rules(self):
        self.authenticate()

        for value in (
            'true',
            'True',
            'yes',
            '1',
            1,
            1.0,
            0,
            False,
            None,
            [],
            {},
        ):
            with self.subTest(value=value):
                payload = self.payload()
                payload['accepted_rules'] = value

                self.assert_invalid_submission(payload)

    def test_strict_question_id(self):
        self.authenticate()

        question_id = self.quiz['questions'][0].pk

        for value in (
            str(question_id),
            float(question_id),
            True,
            False,
            None,
            0,
            -1,
            [],
            {},
        ):
            with self.subTest(value=value):
                payload = self.payload()
                payload['answers'][0]['question_id'] = value

                self.assert_invalid_submission(payload)

    def test_strict_choice_id(self):
        self.authenticate()

        choice_id = self.quiz['correct_choices'][0].pk

        for value in (
            str(choice_id),
            float(choice_id),
            True,
            False,
            None,
            0,
            -1,
            [],
            {},
        ):
            with self.subTest(value=value):
                payload = self.payload()
                payload['answers'][0]['choice_id'] = value

                self.assert_invalid_submission(payload)

    def test_strict_answers_structure(self):
        self.authenticate()

        for value in (
            None,
            {},
            'invalid',
            1,
            True,
            [],
            [None],
            [True],
            [1],
            ['invalid'],
            [[]],
        ):
            with self.subTest(value=value):
                payload = self.payload()
                payload['answers'] = value

                self.assert_invalid_submission(payload)

    def test_unknown_submission_fields_rejected(self):
        self.authenticate()

        for field, value in (
            ('score', 100),
            ('maximum_score', 100),
            ('score_percentage', 100),
            ('is_eligible', True),
            ('user_id', self.user.pk),
            ('contest_id', self.contest.pk),
            ('status', 'completed'),
        ):
            with self.subTest(field=field):
                payload = self.payload()
                payload[field] = value

                self.assert_invalid_submission(payload)

    def test_unknown_answer_fields_rejected(self):
        self.authenticate()

        for field, value in (
            ('is_correct', True),
            ('points', 100),
            ('score', 100),
            ('explanation', 'Unauthorized input'),
        ):
            with self.subTest(field=field):
                payload = self.payload()
                payload['answers'][0][field] = value

                self.assert_invalid_submission(payload)

    # =====================================================
    # STRICT EVENT INPUT VALIDATION
    # =====================================================

    def assert_invalid_event(self, payload):
        response = self.event(payload)

        self.assertEqual(
            response.status_code,
            400,
            response.data,
        )

        self.assertFalse(
            ContestEvent.objects.filter(
                contest=self.contest,
            ).exists()
        )

    def test_strict_event_sponsor_id(self):
        from .factories import create_contest_sponsor

        sponsorship = create_contest_sponsor(
            contest=self.contest,
        )

        sponsor_id = sponsorship.sponsor_id

        for value in (
            str(sponsor_id),
            float(sponsor_id),
            True,
            False,
            None,
            0,
            -1,
            [],
            {},
        ):
            with self.subTest(value=value):
                self.assert_invalid_event({
                    'event_type': 'sponsor_click',
                    'visitor_id': str(uuid4()),
                    'sponsor_id': value,
                })

    def test_strict_event_visitor_id(self):
        for value in (
            1,
            0,
            True,
            False,
            None,
            [],
            {},
            '',
            'invalid-uuid',
        ):
            with self.subTest(value=value):
                self.assert_invalid_event({
                    'event_type': 'view',
                    'visitor_id': value,
                })

    def test_unknown_event_fields_rejected(self):
        for field, value in (
            ('user_id', self.user.pk),
            ('contest_id', self.contest.pk),
            ('session_key', 'unauthorized'),
            ('created_at', timezone.now().isoformat()),
        ):
            with self.subTest(field=field):
                self.assert_invalid_event({
                    'event_type': 'view',
                    'visitor_id': str(uuid4()),
                    field: value,
                })

    # =====================================================
    # VALID STRICT SUBMISSION
    # =====================================================

    def test_strict_valid_json_submission(self):
        self.authenticate()

        payload = self.payload()

        self.assertIs(
            type(payload['accepted_rules']),
            bool,
        )

        for answer in payload['answers']:
            self.assertIs(
                type(answer['question_id']),
                int,
            )

            self.assertIs(
                type(answer['choice_id']),
                int,
            )

        response = self.submit(payload)

        self.assertEqual(
            response.status_code,
            201,
            response.data,
        )

        participation = Participation.objects.get(
            contest=self.contest,
            user=self.user,
        )

        self.assertTrue(participation.accepted_rules)
        self.assertTrue(participation.is_eligible)

        self.assertEqual(
            participation.score,
            participation.maximum_score,
        )

    # =====================================================
    # WINNER TIMESTAMP PROTECTION
    # =====================================================

    def make_temporal_winner(self, **overrides):
        contest = create_completed_contest()
        participation = create_eligible_participation(
            contest=contest, user=self.user,
        )
        defaults = {
            'draw': create_draw(contest=contest),
            'participation': participation,
            'status': Winner.Status.CONFIRMED,
            'is_published': True,
            'published_at': timezone.now(),
        }
        defaults.update(overrides)
        return contest, create_winner(**defaults)

    def assert_temporal_winner_hidden(self, contest):
        self.client.credentials()
        response = self.client.get(self.url('contest-winners', contest))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['winners'], [])
        response = self.client.get(self.url('official-winners-list'))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(contest.slug, [row['contest_slug'] for row in response.data['results']])
        self.authenticate()
        data = self.personal(contest)
        self.assertTrue(data['draw_completed'])
        self.assertIsNone(data['has_won'])
        self.assertIsNone(data['winner'])
        response = self.client.get(self.url('my-participation-list'))
        row = next(r for r in self.rows(response) if r['contest_id'] == contest.pk)
        self.assertIsNone(row['has_won'])
        self.assertIsNone(row['winner'])

    def test_invalid_publication_dates_hidden(self):
        contest, winner = self.make_temporal_winner()
        for value in (None, contest.ends_at - timedelta(seconds=1),
                      timezone.now() + timedelta(days=1)):
            with self.subTest(value=value):
                Winner.objects.filter(pk=winner.pk).update(published_at=value)
                self.assert_temporal_winner_hidden(contest)

    def test_invalid_delivery_dates_hidden(self):
        contest, winner = self.make_temporal_winner(
            status=Winner.Status.DELIVERED, delivered_at=timezone.now(),
        )
        for value in (None, contest.ends_at - timedelta(seconds=1),
                      timezone.now() + timedelta(days=1)):
            with self.subTest(value=value):
                Winner.objects.filter(pk=winner.pk).update(delivered_at=value)
                self.assert_temporal_winner_hidden(contest)

    def test_finalized_invalid_winner_not_reported_as_loser(self):
        contest, winner = self.make_temporal_winner()
        contest.results_finalized_at = timezone.now()
        contest.save(update_fields=['results_finalized_at'])
        Winner.objects.filter(pk=winner.pk).update(
            published_at=contest.ends_at - timedelta(seconds=1),
        )
        self.assert_temporal_winner_hidden(contest)
        self.assertTrue(self.personal(contest)['results_are_finalized'])

    def test_winner_dates_at_closure_are_visible(self):
        contest, winner = self.make_temporal_winner(
            status=Winner.Status.DELIVERED, delivered_at=timezone.now(),
        )
        Winner.objects.filter(pk=winner.pk).update(
            published_at=contest.ends_at, delivered_at=contest.ends_at,
        )
        response = self.client.get(self.url('contest-winners', contest))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['winners']), 1)
        self.assertTrue(response.data['winners'][0]['is_delivered'])
        self.authenticate()
        data = self.personal(contest)
        self.assertIs(data['has_won'], True)
        self.assertEqual(data['winner']['id'], winner.pk)

    def test_delivery_before_publication_is_visible(self):
        contest, winner = self.make_temporal_winner(
            status=Winner.Status.DELIVERED, delivered_at=timezone.now(),
        )
        Winner.objects.filter(pk=winner.pk).update(delivered_at=contest.ends_at)
        response = self.client.get(self.url('contest-winners', contest))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['winners']), 1)
        self.assertTrue(response.data['winners'][0]['is_delivered'])
        self.authenticate()
        self.assertIs(self.personal(contest)['has_won'], True)

    def test_future_finalization_hidden(self):
        contest = create_completed_contest()
        create_draw(contest=contest)
        create_eligible_participation(contest=contest, user=self.user)
        contest.results_finalized_at = timezone.now() + timedelta(days=1)
        contest.save(update_fields=['results_finalized_at'])
        for endpoint in ('contest-detail', 'contest-winners'):
            response = self.client.get(self.url(endpoint, contest))
            self.assertEqual(response.status_code, 200, response.data)
            self.assertFalse(response.data['results_are_finalized'])
            self.assertIsNone(response.data['results_finalized_at'])
        self.authenticate()
        data = self.personal(contest)
        self.assertFalse(data['results_are_finalized'])
        self.assertIsNone(data['results_finalized_at'])
        self.assertIsNone(data['has_won'])

    # =====================================================
    # SPONSOR EVENT API INTEGRATION
    # =====================================================

    def test_authenticated_sponsor_click(self):
        sponsor = create_contest_sponsor(contest=self.contest).sponsor
        self.authenticate()
        response = self.event({
            'event_type': 'sponsor_click', 'sponsor_id': sponsor.pk,
        })
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.data), {'event_type', 'created_at'})
        self.assertEqual(response.data['event_type'], 'sponsor_click')
        self.assert_private(response)
        event = ContestEvent.objects.get(contest=self.contest)
        self.assertEqual(event.event_type, 'sponsor_click')
        self.assertEqual(event.sponsor_id, sponsor.pk)
        self.assertEqual(event.user_id, self.user.pk)
        self.assertEqual(event.session_key, '')

    def test_anonymous_sponsor_click(self):
        sponsor = create_contest_sponsor(contest=self.contest).sponsor
        visitor = str(uuid4())
        response = self.event({
            'event_type': 'sponsor_click', 'sponsor_id': sponsor.pk,
            'visitor_id': visitor,
        })
        self.assertEqual(response.status_code, 201, response.data)
        self.assert_private(response)
        event = ContestEvent.objects.get(contest=self.contest)
        self.assertEqual(event.event_type, 'sponsor_click')
        self.assertEqual(event.sponsor_id, sponsor.pk)
        self.assertIsNone(event.user_id)
        self.assertEqual(event.session_key, visitor)

    def test_foreign_sponsor_click_rejected(self):
        other = create_open_contest()
        sponsor = create_contest_sponsor(contest=other).sponsor
        response = self.event({
            'event_type': 'sponsor_click', 'sponsor_id': sponsor.pk,
            'visitor_id': str(uuid4()),
        })
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data['code'], 'invalid_contest_sponsor')
        self.assertFalse(ContestEvent.objects.exists())

    def test_inactive_sponsor_click_rejected(self):
        sponsor = create_contest_sponsor(contest=self.contest).sponsor
        sponsor.is_active = False
        sponsor.save(update_fields=['is_active'])
        self.authenticate()
        response = self.event({
            'event_type': 'sponsor_click', 'sponsor_id': sponsor.pk,
        })
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data['code'], 'invalid_contest_sponsor')
        self.assertFalse(ContestEvent.objects.exists())

    def test_repeated_sponsor_clicks_are_recorded(self):
        sponsor = create_contest_sponsor(contest=self.contest).sponsor
        visitor = str(uuid4())
        payload = {
            'event_type': 'sponsor_click', 'sponsor_id': sponsor.pk,
            'visitor_id': visitor,
        }
        for _ in range(2):
            response = self.event(payload)
            self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(ContestEvent.objects.count(), 2)
        self.assertEqual(ContestEvent.objects.filter(
            contest=self.contest, sponsor=sponsor,
            event_type='sponsor_click', user__isnull=True,
            session_key=visitor,
        ).count(), 2)

    def test_shared_sponsor_events_are_isolated_by_contest(self):
        sponsor = create_contest_sponsor(contest=self.contest).sponsor
        other = create_open_contest()
        create_contest_sponsor(contest=other, sponsor=sponsor)
        self.authenticate()
        payload = {
            'event_type': 'sponsor_click', 'sponsor_id': sponsor.pk,
        }
        for contest in (self.contest, other, other):
            response = self.event(payload, contest=contest)
            self.assertEqual(response.status_code, 201, response.data)
        events = ContestEvent.objects.filter(
            sponsor=sponsor, user=self.user, event_type='sponsor_click',
        )
        self.assertEqual(ContestEvent.objects.count(), 3)
        self.assertEqual(events.filter(contest=self.contest).count(), 1)
        self.assertEqual(events.filter(contest=other).count(), 2)

    # =====================================================
    # MY PARTICIPATIONS PAGINATION
    # =====================================================

    def test_my_participations_empty_page(self):
        self.authenticate()

        response = self.client.get(
            self.url('my-participation-list')
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {
            'count': 0,
            'next': None,
            'previous': None,
            'results': [],
        })

        self.assert_private(response)

    def test_my_participations_pagination(self):
        participations = []

        for _ in range(15):
            participation = create_eligible_participation(
                contest=create_closed_contest(),
                user=self.user,
            )
            participations.append(participation)

        self.authenticate()

        url = self.url('my-participation-list')

        expected_ids = [
            p.pk for p in sorted(
                participations,
                key=lambda p: (p.submitted_at, p.pk),
                reverse=True,
            )
        ]

        first = self.client.get(url, {'page': 1})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data['count'], 15)
        self.assertEqual(len(first.data['results']), 12)
        self.assertIsNotNone(first.data['next'])
        self.assertIsNone(first.data['previous'])

        self.assertEqual(
            [r['id'] for r in first.data['results']],
            expected_ids[:12],
        )

        second = self.client.get(url, {'page': 2})

        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data['count'], 15)
        self.assertEqual(len(second.data['results']), 3)
        self.assertIsNone(second.data['next'])
        self.assertIsNotNone(second.data['previous'])

        self.assertEqual(
            [r['id'] for r in second.data['results']],
            expected_ids[12:],
        )

        self.assert_private(first)
        self.assert_private(second)

    def test_my_participations_invalid_page(self):
        self.authenticate()

        url = self.url('my-participation-list')

        for page in (0, -1, 999, 'invalid'):
            with self.subTest(page=page):
                response = self.client.get(
                    url,
                    {'page': page},
                )

                self.assertEqual(response.status_code, 404)
                self.assert_private(response)

    def test_my_participations_pagination_isolation(self):
        own = create_eligible_participation(
            contest=self.contest,
            user=self.user,
        )

        for _ in range(15):
            create_eligible_participation(
                contest=create_closed_contest(),
            )

        self.authenticate()

        response = self.client.get(
            self.url('my-participation-list')
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertIsNone(response.data['next'])

        self.assertEqual(
            [r['id'] for r in response.data['results']],
            [own.pk],
        )

        self.assert_private(response)

    def test_my_participations_pagination_fixed_size(self):
        for _ in range(13):
            create_eligible_participation(
                contest=create_closed_contest(),
                user=self.user,
            )

        self.authenticate()

        response = self.client.get(
            self.url('my-participation-list'),
            {'page_size': 100},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 13)
        self.assertEqual(len(response.data['results']), 12)

    def test_my_participations_pagination_language(self):
        contest = create_closed_contest()

        create_contest_translation(
            contest=contest,
            language='rw',
            title='Irushanwa',
        )

        create_eligible_participation(
            contest=contest,
            user=self.user,
        )

        self.authenticate()

        response = self.client.get(
            self.url('my-participation-list'),
            {'lang': 'rw', 'page': 1},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)

        self.assertEqual(
            response.data['results'][0]['contest_title'],
            'Irushanwa',
        )

    # =====================================================
    # CANCELLATION API INTEGRATION
    # =====================================================

    def cancel_for_api(self, contest=None):
        return cancel_contest(
            contest_id=(contest or self.contest).pk,
            operator=create_admin(),
            reason='Confidential internal cancellation reason',
        )

    def assert_canceled_history(self, row, participation):
        self.assertEqual(row['id'], participation.pk)
        self.assertEqual(row['contest_id'], participation.contest_id)
        self.assertEqual(row['contest_status'], Contest.Status.CANCELED)
        self.assertTrue(row['accepted_rules'])
        self.assertFalse(row['results_available'])
        self.assertFalse(row['draw_completed'])
        self.assertFalse(row['results_are_finalized'])
        for field in ('score', 'score_percentage', 'is_eligible',
                      'has_won', 'winner', 'results_finalized_at'):
            self.assertIsNone(row[field], field)
        for field in ('cancellation_reason', 'canceled_by',
                      'canceled_by_id', 'canceled_at'):
            self.assertNotIn(field, row)
        self.assertNotIn('Confidential internal cancellation reason', str(row))

    def test_real_cancellation_removes_public_visibility(self):
        for name in ('contest-list', 'contest-current'):
            self.assertIn(self.contest.pk, [r['id'] for r in self.rows(
                self.client.get(self.url(name)))])
        self.cancel_for_api()
        for name in ('contest-list', 'contest-current'):
            self.assertNotIn(self.contest.pk, [r['id'] for r in self.rows(
                self.client.get(self.url(name)))])
        for name in ('contest-detail', 'contest-winners'):
            response = self.client.get(self.url(name, self.contest))
            self.assertEqual(response.status_code, 404, response.data)
            self.assertIn('no-store', response['Cache-Control'])

    def test_real_cancellation_blocks_new_submission(self):
        self.cancel_for_api()
        self.authenticate()
        response = self.submit()
        self.assertEqual(response.status_code, 404, response.data)
        self.assertFalse(Participation.objects.filter(contest=self.contest).exists())
        self.assertFalse(ContestEvent.objects.filter(contest=self.contest).exists())
        self.assert_private(response)

    def test_real_cancellation_blocks_marketing_events(self):
        self.cancel_for_api()
        for event_type in ('view', 'start', 'share'):
            with self.subTest(event_type=event_type):
                response = self.event({'event_type': event_type,
                                       'visitor_id': str(uuid4())})
                self.assertEqual(response.status_code, 404, response.data)
        self.assertFalse(ContestEvent.objects.filter(contest=self.contest).exists())

    def test_real_cancellation_preserves_submitted_participation(self):
        self.authenticate()
        self.assertEqual(self.submit().status_code, 201)
        participation = Participation.objects.get(contest=self.contest, user=self.user)
        before = self.personal()
        self.cancel_for_api()
        response = self.client.get(self.url('my-participation-status', self.contest))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['has_participated'])
        self.assert_canceled_history(response.data['participation'], participation)
        self.assertEqual(response.data['participation']['submitted_at'], before['submitted_at'])
        self.assert_private(response)
        response = self.client.get(self.url('my-participation-list'))
        rows = self.rows(response)
        self.assertEqual(len(rows), 1)
        self.assert_canceled_history(rows[0], participation)
        self.assert_private(response)
        participation.refresh_from_db()
        self.assertEqual(participation.score, participation.maximum_score)
        self.assertTrue(participation.is_eligible)

    def test_cancel_closed_contest_hides_previously_visible_results(self):
        contest = create_closed_contest()
        participation = create_eligible_participation(contest=contest, user=self.user)
        self.authenticate()
        before = self.personal(contest)
        self.assertTrue(before['results_available'])
        self.assertEqual(before['score'], participation.score)
        self.cancel_for_api(contest)
        self.assert_canceled_history(self.personal(contest), participation)
        rows = self.rows(self.client.get(self.url('my-participation-list')))
        self.assert_canceled_history(rows[0], participation)

    def test_real_cancellation_history_isolated_between_users(self):
        own = create_eligible_participation(contest=self.contest, user=self.user)
        other = create_user()
        theirs = create_ineligible_participation(contest=self.contest, user=other)
        self.cancel_for_api()
        for user, participation in ((self.user, own), (other, theirs)):
            self.authenticate(user)
            self.assert_canceled_history(self.personal(), participation)
            rows = self.rows(self.client.get(self.url('my-participation-list')))
            self.assertEqual([row['id'] for row in rows], [participation.pk])
        self.authenticate(create_user())
        response = self.client.get(self.url('my-participation-status', self.contest))
        self.assertEqual(response.status_code, 404, response.data)
        self.assert_private(response)
        self.assertEqual(self.rows(self.client.get(self.url('my-participation-list'))), [])
        self.client.credentials()
        self.assertEqual(self.client.get(self.url('my-participation-status', self.contest)).status_code, 401)

    def test_real_cancellation_history_pagination(self):
        participations = []
        for index in range(13):
            contest = create_closed_contest()
            participation = create_eligible_participation(contest=contest, user=self.user)
            participations.append(participation)
            if index != 6:
                self.cancel_for_api(contest)
        self.authenticate()
        expected = sorted(participations, key=lambda p: (p.submitted_at, p.pk), reverse=True)
        url = self.url('my-participation-list')
        for page, batch in ((1, expected[:12]), (2, expected[12:])):
            response = self.client.get(url, {'page': page})
            rows = self.rows(response)
            self.assertEqual(response.data['count'], 13)
            self.assertEqual([row['id'] for row in rows], [p.pk for p in batch])
            for row, participation in zip(rows, batch):
                if participation.pk == participations[6].pk:
                    self.assertEqual(row['contest_status'], Contest.Status.CLOSED)
                    self.assertTrue(row['results_available'])
                else:
                    self.assert_canceled_history(row, participation)
            self.assert_private(response)

    def test_real_cancellation_history_translations(self):
        create_contest_translation(contest=self.contest, language='rw', title='Irushanwa')
        participation = create_eligible_participation(contest=self.contest, user=self.user)
        self.authenticate()
        english = self.client.get(self.url('my-participation-status', self.contest), {'lang': 'en'})
        self.assertEqual(english.status_code, 200, english.data)
        english_title = english.data['participation']['contest_title']
        self.cancel_for_api()
        for language, title in (('en', english_title), ('rw', 'Irushanwa')):
            with self.subTest(language=language):
                response = self.client.get(self.url('my-participation-status', self.contest), {'lang': language})
                self.assertEqual(response.status_code, 200, response.data)
                row = response.data['participation']
                self.assertEqual(row['contest_title'], title)
                self.assert_canceled_history(row, participation)
                self.assert_private(response)
                response = self.client.get(self.url('my-participation-list'), {'lang': language})
                row = self.rows(response)[0]
                self.assertEqual(row['contest_title'], title)
                self.assert_canceled_history(row, participation)
                self.assert_private(response)

    # =====================================================
    # OFFICIAL WINNERS API
    # =====================================================

    def test_official_winners_empty_page(self):
        response = self.client.get(self.url('official-winners-list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {
            'count': 0, 'next': None, 'previous': None, 'results': [],
        })

    def test_official_winners_public_visibility(self):
        contest = create_completed_contest()
        self.user.full_name = 'Eric Mukamana'
        self.user.save(update_fields=['full_name'])
        participation = create_eligible_participation(contest=contest, user=self.user)
        winner = create_published_winner(draw=create_draw(contest=contest), participation=participation)
        response = self.client.get(self.url('official-winners-list'))
        rows = self.rows(response)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row['contest_slug'], contest.slug)
        self.assertEqual(row['contest_status'], Contest.Status.COMPLETED)
        self.assertFalse(row['results_are_finalized'])
        self.assertEqual(len(row['winners']), 1)
        public_winner = row['winners'][0]
        self.assertEqual(public_winner['id'], winner.pk)
        self.assertEqual(public_winner['winner_name'], 'Eric M.')
        self.assertEqual(set(public_winner), {'id', 'winner_name', 'prize', 'is_delivered', 'published_at'})
        self.assertNotIn(self.user.email, str(response.data))
        self.assertNotIn(self.user.full_name, str(response.data))

    def test_official_winners_excludes_unpublished(self):
        contest = create_completed_contest()
        create_winner(draw=create_draw(contest=contest), status=Winner.Status.CONFIRMED, is_published=False)
        create_completed_contest()
        response = self.client.get(self.url('official-winners-list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 0)
        self.assertEqual(response.data['results'], [])

    def test_official_winners_excludes_disqualified(self):
        contest = create_completed_contest()
        winner = create_published_winner(draw=create_draw(contest=contest))
        url = self.url('official-winners-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        winner.status = Winner.Status.DISQUALIFIED
        winner.is_published = False
        winner.published_at = None
        winner.save(update_fields=['status', 'is_published', 'published_at'])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 0)

    def test_official_winners_excludes_ineligible(self):
        contest = create_completed_contest()
        winner = create_published_winner(draw=create_draw(contest=contest))
        Participation.objects.filter(pk=winner.participation_id).update(is_eligible=False)
        response = self.client.get(self.url('official-winners-list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 0)

    def test_official_winners_excludes_noncompleted(self):
        contest = create_completed_contest()
        create_published_winner(draw=create_draw(contest=contest))
        url = self.url('official-winners-list')
        for state in (Contest.Status.DRAFT, Contest.Status.PUBLISHED,
                      Contest.Status.CLOSED, Contest.Status.CANCELED):
            with self.subTest(state=state):
                Contest.objects.filter(pk=contest.pk).update(status=state)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data['count'], 0)

    def test_official_winners_translations(self):
        contest = create_completed_contest()
        create_contest_translation(contest=contest, language='en', title='Fitness Knowledge Quiz')
        create_contest_translation(contest=contest, language='rw', title='Irushanwa ry’Imyitozo')
        create_published_winner(draw=create_draw(contest=contest))
        url = self.url('official-winners-list')
        for language, title in (('en', 'Fitness Knowledge Quiz'),
                                ('rw', 'Irushanwa ry’Imyitozo'),
                                ('fr', 'Fitness Knowledge Quiz')):
            with self.subTest(language=language):
                rows = self.rows(self.client.get(url, {'lang': language}))
                self.assertEqual(rows[0]['contest_title'], title)

    def test_official_winners_pagination(self):
        contests = []
        for _ in range(13):
            contest = create_completed_contest()
            create_published_winner(
                draw=create_draw(contest=contest),
                participation=create_eligible_participation(contest=contest, user=self.user),
            )
            contests.append(contest)
        expected = [c.slug for c in sorted(contests, key=lambda c: (c.ends_at, c.pk), reverse=True)]
        url = self.url('official-winners-list')
        first = self.client.get(url, {'page': 1, 'page_size': 100})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data['count'], 13)
        self.assertEqual(len(first.data['results']), 12)
        self.assertIsNotNone(first.data['next'])
        self.assertIsNone(first.data['previous'])
        self.assertEqual([r['contest_slug'] for r in first.data['results']], expected[:12])
        second = self.client.get(url, {'page': 2})
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data['count'], 13)
        self.assertEqual(len(second.data['results']), 1)
        self.assertIsNone(second.data['next'])
        self.assertIsNotNone(second.data['previous'])
        self.assertEqual([r['contest_slug'] for r in second.data['results']], expected[12:])

    def test_official_winners_invalid_page(self):
        url = self.url('official-winners-list')
        for page in (0, -1, 999, 'invalid'):
            with self.subTest(page=page):
                response = self.client.get(url, {'page': page})
                self.assertEqual(response.status_code, 404)
                self.assertIn('no-store', response['Cache-Control'])

    def test_official_winners_matches_contest_endpoint(self):
        contest = create_completed_contest(results_finalized_at=timezone.now())
        create_published_winner(draw=create_draw(contest=contest),
                                status=Winner.Status.DELIVERED, delivered_at=timezone.now())
        for language in ('en', 'rw'):
            with self.subTest(language=language):
                individual = self.client.get(self.url('contest-winners', contest), {'lang': language})
                official = self.client.get(self.url('official-winners-list'), {'lang': language})
                self.assertEqual(individual.status_code, 200)
                rows = self.rows(official)
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0], individual.data)
                self.assertTrue(rows[0]['results_are_finalized'])
                self.assertTrue(rows[0]['winners'][0]['is_delivered'])
