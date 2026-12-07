
from datetime import date, timedelta
from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from .models import Patient, PatientVisit


class PatientVisitTests(TestCase):

    def setUp(self):
        self.admin = CustomUser.objects.create_user(
            username='admin@example.com',
            email='admin@example.com',
            password='password123',
            role='ADMIN'
        )

        self.worker = CustomUser.objects.create_user(
            username='worker@example.com',
            email='worker@example.com',
            password='password123',
            role='HEALTH_WORKER'
        )

        self.other_worker = CustomUser.objects.create_user(
            username='other@example.com',
            email='other@example.com',
            password='password123',
            role='HEALTH_WORKER'
        )

        self.patient = Patient.objects.create(
            first_name='Juan',
            last_name='Dela Cruz',
            birth_date=date(2000, 1, 1),
            sex='MALE',
            address='Cebu City',
            created_by=self.worker
        )

        self.other_patient = Patient.objects.create(
            first_name='Maria',
            last_name='Santos',
            birth_date=date(1998, 5, 10),
            sex='FEMALE',
            address='Cebu City',
            created_by=self.other_worker
        )

        self.visit = PatientVisit.objects.create(
            patient=self.patient,
            visit_date=date.today(),
            purpose='CONSULTATION',
            notes='Initial consultation',
            created_by=self.worker
        )

        self.other_visit = PatientVisit.objects.create(
            patient=self.other_patient,
            visit_date=date.today(),
            purpose='FOLLOW_UP',
            notes='Follow-up',
            created_by=self.other_worker
        )

    # TEST 1: Create a patient visit
    def test_create_visit(self):
        self.client.force_login(self.worker)

        response = self.client.post(reverse('visit_create'), {
            'patient': self.patient.id,
            'visit_date': date.today(),
            'purpose': 'CONSULTATION',
            'notes': 'New consultation'
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(PatientVisit.objects.count(), 3)

    # TEST 2: Reject future visit dates
    def test_future_visit_date_is_invalid(self):
        self.client.force_login(self.worker)

        response = self.client.post(reverse('visit_create'), {
            'patient': self.patient.id,
            'visit_date': date.today() + timedelta(days=1),
            'purpose': 'CONSULTATION',
            'notes': 'Future visit'
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(PatientVisit.objects.count(), 2)

    # TEST 3: Reject invalid visit purposes
    def test_invalid_visit_purpose(self):
        self.client.force_login(self.worker)

        response = self.client.post(reverse('visit_create'), {
            'patient': self.patient.id,
            'visit_date': date.today(),
            'purpose': 'INVALID',
            'notes': 'Invalid purpose'
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(PatientVisit.objects.count(), 2)

    # TEST 4: Require login
    def test_visit_requires_login(self):
        response = self.client.get(reverse('visit_list'))

        self.assertEqual(response.status_code, 302)

    def test_patient_and_visit_back_links_keep_safe_parent_routes_and_list_filters(self):
        self.client.force_login(self.worker)

        patient_list = self.client.get(
            reverse('patient_list') + '?search=Juan&include_inactive=1'
        )
        self.assertContains(
            patient_list,
            f'href="{reverse("health_worker_dashboard")}"',
        )
        self.assertContains(
            patient_list,
            f'href="{reverse("patient_detail", args=[self.patient.pk])}?search=Juan&amp;include_inactive=1"',
        )

        patient_detail = self.client.get(
            reverse('patient_detail', args=[self.patient.pk])
            + '?search=Juan&include_inactive=1'
        )
        self.assertContains(
            patient_detail,
            f'href="{reverse("patient_list")}?search=Juan&amp;include_inactive=1"',
        )

        visit_create = self.client.get(reverse('visit_create'))
        self.assertContains(visit_create, f'href="{reverse("visit_list")}"')

        visit_update = self.client.get(reverse('visit_update', args=[self.visit.pk]))
        self.assertContains(
            visit_update,
            f'href="{reverse("patient_detail", args=[self.patient.pk])}"',
        )

    # TEST 5: Prevent access to another worker's visit
    def test_cannot_view_other_workers_visit(self):
        self.client.force_login(self.worker)

        response = self.client.get(
            reverse('visit_detail', args=[self.other_visit.id])
        )

        self.assertEqual(response.status_code, 404)

    # TEST 6: Prevent editing another worker's visit
    def test_cannot_edit_other_workers_visit(self):
        self.client.force_login(self.worker)

        response = self.client.get(
            reverse('visit_update', args=[self.other_visit.id])
        )

        self.assertEqual(response.status_code, 404)

    # TEST 7: Prevent deleting another worker's visit
    def test_cannot_delete_other_workers_visit(self):
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('visit_delete', args=[self.other_visit.id])
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(PatientVisit.objects.count(), 2)

    # TEST 8: Allow admin to view another worker's visit
    def test_admin_can_view_all_visits(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('visit_detail', args=[self.other_visit.id])
        )

        self.assertEqual(response.status_code, 200)

    def test_invalid_visit_id_returns_404(self):
        self.client.force_login(self.worker)

        response = self.client.get(
            reverse('visit_detail', args=[99999])
        )

        self.assertEqual(response.status_code, 404)

    def test_update_visit(self):
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('visit_update', args=[self.visit.id]),
            {
                'patient': self.patient.id,
                'visit_date': date.today(),
                'purpose': 'FOLLOW_UP',
                'notes': 'Updated consultation'
            }
        )

        self.visit.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.visit.purpose, 'FOLLOW_UP')
        self.assertEqual(self.visit.notes, 'Updated consultation')

        # TEST 11: Successfully delete a patient visit
    def test_delete_visit(self):
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('visit_delete', args=[self.visit.id])
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            PatientVisit.objects.filter(id=self.visit.id).exists()
        )


class PatientDeactivationTests(TestCase):
    def setUp(self):
        self.admin = CustomUser.objects.create_user(
            username='deactivation-admin@example.com',
            email='deactivation-admin@example.com',
            password='ValidPass123!',
            role='ADMIN',
        )
        self.worker = CustomUser.objects.create_user(
            username='deactivation-worker@example.com',
            email='deactivation-worker@example.com',
            password='ValidPass123!',
            role='HEALTH_WORKER',
        )
        self.other_worker = CustomUser.objects.create_user(
            username='deactivation-other@example.com',
            email='deactivation-other@example.com',
            password='ValidPass123!',
            role='HEALTH_WORKER',
        )
        self.patient = Patient.objects.create(
            first_name='Ana',
            last_name='Reyes',
            birth_date=date(1990, 2, 3),
            sex='FEMALE',
            address='Cebu City',
            created_by=self.worker,
        )
        self.visit = PatientVisit.objects.create(
            patient=self.patient,
            visit_date=date.today(),
            purpose='CONSULTATION',
            created_by=self.worker,
        )
        self.other_patient = Patient.objects.create(
            first_name='Ben',
            last_name='Cruz',
            birth_date=date(1988, 4, 5),
            sex='MALE',
            address='Cebu City',
            created_by=self.other_worker,
        )

    def test_deactivation_preserves_patient_and_visit_history(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('patient_delete', args=[self.patient.pk]))

        self.patient.refresh_from_db()
        self.assertRedirects(response, reverse('patient_list'))
        self.assertFalse(self.patient.is_active)
        self.assertTrue(PatientVisit.objects.filter(pk=self.visit.pk).exists())

    def test_inactive_patient_is_hidden_until_filter_is_enabled(self):
        self.patient.is_active = False
        self.patient.save(update_fields=['is_active'])
        self.client.force_login(self.admin)

        active_response = self.client.get(reverse('patient_list'))
        inactive_response = self.client.get(
            reverse('patient_list'),
            {'include_inactive': '1'},
        )

        self.assertNotIn(self.patient, active_response.context['patients'])
        self.assertIn(self.patient, inactive_response.context['patients'])

    def test_health_worker_can_reactivate_own_patient(self):
        self.patient.is_active = False
        self.patient.save(update_fields=['is_active'])
        self.client.force_login(self.worker)

        response = self.client.post(reverse('patient_reactivate', args=[self.patient.pk]))

        self.patient.refresh_from_db()
        self.assertRedirects(response, reverse('patient_detail', args=[self.patient.pk]))
        self.assertTrue(self.patient.is_active)
        self.assertTrue(PatientVisit.objects.filter(pk=self.visit.pk).exists())

    def test_health_worker_cannot_deactivate_another_workers_patient(self):
        self.client.force_login(self.worker)
        response = self.client.post(
            reverse('patient_delete', args=[self.other_patient.pk])
        )
        self.assertEqual(response.status_code, 404)
        self.other_patient.refresh_from_db()
        self.assertTrue(self.other_patient.is_active)

    def test_inactive_patient_cannot_receive_a_new_visit(self):
        self.patient.is_active = False
        self.patient.save(update_fields=['is_active'])
        self.client.force_login(self.worker)

        response = self.client.post(reverse('visit_create'), {
            'patient': self.patient.pk,
            'visit_date': date.today(),
            'purpose': 'FOLLOW_UP',
            'notes': 'This visit must be rejected.',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(PatientVisit.objects.count(), 1)
        self.assertTrue(response.context['form'].errors['patient'])

    def test_existing_visit_for_inactive_patient_can_still_be_updated(self):
        self.patient.is_active = False
        self.patient.save(update_fields=['is_active'])
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('visit_update', args=[self.visit.pk]),
            {
                'patient': self.patient.pk,
                'visit_date': date.today(),
                'purpose': 'FOLLOW_UP',
                'notes': 'Historical visit updated.',
            },
        )

        self.visit.refresh_from_db()
        self.assertRedirects(response, reverse('visit_detail', args=[self.visit.pk]))
        self.assertEqual(self.visit.notes, 'Historical visit updated.')
