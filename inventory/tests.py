from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from patients.models import Patient, PatientVisit

from .models import (
    DispenseLine,
    DispenseTransaction,
    Medicine,
    MedicineCategory,
    StockAllocation,
    StockBatch,
)


class InventoryFeatureTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.admin = CustomUser.objects.create_user(
            username='inventory-admin@example.com',
            email='inventory-admin@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.ADMIN,
        )
        self.worker = CustomUser.objects.create_user(
            username='inventory-worker@example.com',
            email='inventory-worker@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.HEALTH_WORKER,
        )
        self.category = MedicineCategory.objects.create(name='Analgesics')
        self.medicine = Medicine.objects.create(
            category=self.category,
            code='MED-001',
            generic_name='Paracetamol',
            form='Tablet',
            strength='500 mg',
            dispensing_unit='tablet',
            low_stock_threshold=5,
        )

    def add_batch(self, batch_number, quantity, expiry, remaining=None):
        return StockBatch.objects.create(
            medicine=self.medicine,
            batch_number=batch_number,
            received_on=self.today - timedelta(days=10),
            expires_on=expiry,
            quantity_received=quantity,
            quantity_remaining=quantity if remaining is None else remaining,
            created_by=self.worker,
        )

    def test_inventory_requires_login(self):
        response = self.client.get(reverse('inventory_home'))
        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("inventory_home")}',
        )

    def test_back_buttons_use_named_parent_routes_across_inventory_and_dispensing(self):
        self.client.force_login(self.worker)

        inventory = self.client.get(reverse('inventory_home') + '?search=Paracetamol')
        self.assertContains(inventory, f'href="{reverse("health_worker_dashboard")}"')
        self.assertContains(
            inventory,
            f'href="{reverse("medicine_detail", args=[self.medicine.pk])}?search=Paracetamol"',
        )

        medicine_form = self.client.get(reverse('medicine_create'))
        self.assertContains(medicine_form, f'href="{reverse("inventory_home")}"')

        category_form = self.client.get(reverse('category_create') + '?return_to=medicine_create')
        self.assertContains(category_form, f'href="{reverse("medicine_create")}"')

        medicine_detail = self.client.get(reverse('medicine_detail', args=[self.medicine.pk]))
        self.assertContains(medicine_detail, f'href="{reverse("inventory_home")}"')

        batch_form = self.client.get(reverse('stock_batch_create', args=[self.medicine.pk]))
        self.assertContains(batch_form, f'href="{reverse("medicine_detail", args=[self.medicine.pk])}"')

        dispense_form = self.client.get(reverse('dispense_create'))
        self.assertContains(dispense_form, f'href="{reverse("dispense_list")}"')

        dispense_list = self.client.get(reverse('dispense_list'))
        self.assertContains(dispense_list, f'href="{reverse("health_worker_dashboard")}"')

    def test_admin_and_health_worker_can_view_inventory(self):
        for user in (self.admin, self.worker):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(reverse('inventory_home'))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'Medicine Inventory')

    def test_unknown_role_is_denied(self):
        user = CustomUser.objects.create_user(
            username='other@example.com',
            email='other@example.com',
            password='ValidPass123!',
            role='OTHER',
        )
        self.client.force_login(user)
        self.assertEqual(
            self.client.get(reverse('inventory_home')).status_code,
            403,
        )

    def test_staff_can_add_a_medicine(self):
        self.client.force_login(self.worker)
        response = self.client.post(reverse('medicine_create'), {
            'category': self.category.pk,
            'code': 'MED-002',
            'generic_name': 'Ibuprofen',
            'brand_name': '',
            'form': 'Tablet',
            'strength': '200 mg',
            'dispensing_unit': 'tablet',
            'low_stock_threshold': 10,
            'is_active': 'on',
        })
        medicine = Medicine.objects.get(code='MED-002')
        self.assertRedirects(response, reverse('medicine_detail', args=[medicine.pk]))

    def test_staff_can_create_category(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('category_create'), {
            'name': 'Antibiotics',
            'description': 'Antibiotic medicines',
            'is_active': 'on',
        })
        self.assertRedirects(response, reverse('category_list'))
        self.assertTrue(MedicineCategory.objects.filter(name='Antibiotics').exists())

    def test_category_creation_can_return_to_add_medicine_and_preselect_category(self):
        self.client.force_login(self.worker)
        response = self.client.post(
            f"{reverse('category_create')}?return_to=medicine_create",
            {
                'name': 'Vaccines',
                'description': 'Immunization medicines',
                'is_active': 'on',
                'return_to': 'medicine_create',
            },
        )
        category = MedicineCategory.objects.get(name='Vaccines')
        expected_url = f"{reverse('medicine_create')}?category={category.pk}"
        self.assertRedirects(response, expected_url)

        response = self.client.get(expected_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context['form']['category'].value(),
            category.pk,
        )

    def test_add_medicine_category_field_shows_active_categories_and_action(self):
        inactive = MedicineCategory.objects.create(
            name='Inactive category',
            is_active=False,
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('medicine_create'))

        category_queryset = response.context['form'].fields['category'].queryset
        self.assertIn(self.category, category_queryset)
        self.assertNotIn(inactive, category_queryset)
        self.assertContains(response, 'Create Category')
        self.assertNotContains(response, 'No active medicine categories are available yet.')

    def test_add_medicine_shows_category_empty_state_and_create_action(self):
        self.category.is_active = False
        self.category.save(update_fields=['is_active'])
        self.client.force_login(self.admin)

        response = self.client.get(reverse('medicine_create'))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['has_categories'])
        self.assertContains(response, 'No active medicine categories are available yet.')
        self.assertContains(response, 'return_to=medicine_create')

    def test_duplicate_category_name_is_rejected_by_existing_model_rule(self):
        self.client.force_login(self.admin)

        response = self.client.post(reverse('category_create'), {
            'name': 'Analgesics',
            'description': 'Duplicate should fail',
            'is_active': 'on',
        })

        self.assertEqual(response.status_code, 200)
        self.assertIn('name', response.context['form'].errors)
        self.assertEqual(MedicineCategory.objects.filter(name='Analgesics').count(), 1)

    def test_dashboard_and_authenticated_navigation_use_compact_shared_links(self):
        for user, dashboard_name in (
            (self.admin, 'admin_dashboard'),
            (self.worker, 'health_worker_dashboard'),
        ):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(reverse(dashboard_name))
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                nav = html.split('<nav aria-label="Main navigation">', 1)[1].split('</nav>', 1)[0]
                self.assertIn('Dashboard', nav)
                self.assertIn(reverse('profile'), nav)
                self.assertIn('data-theme-toggle', nav)
                self.assertIn(reverse('logout'), nav)
                self.assertIn(user.email, nav)
                self.assertNotIn('user-avatar', nav)
                self.assertNotIn('default-avatar.svg', nav)
                for feature_url in ('inventory_home', 'dispense_list', 'report_home'):
                    self.assertNotIn(reverse(feature_url), nav)

    def test_received_batch_starts_at_quantity_received(self):
        self.client.force_login(self.worker)
        response = self.client.post(
            reverse('stock_batch_create', args=[self.medicine.pk]),
            {
                'batch_number': 'BATCH-001',
                'received_on': self.today.isoformat(),
                'expires_on': (self.today + timedelta(days=90)).isoformat(),
                'quantity_received': 25,
            },
        )
        batch = StockBatch.objects.get(medicine=self.medicine)
        self.assertRedirects(response, reverse('medicine_detail', args=[self.medicine.pk]))
        self.assertEqual(batch.quantity_received, 25)
        self.assertEqual(batch.quantity_remaining, 25)
        self.assertEqual(batch.created_by, self.worker)

    def test_expiry_must_be_after_receipt_date(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('stock_batch_create', args=[self.medicine.pk]),
            {
                'batch_number': 'BAD-DATES',
                'received_on': self.today.isoformat(),
                'expires_on': self.today.isoformat(),
                'quantity_received': 5,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('expires_on', response.context['form'].errors)
        self.assertFalse(StockBatch.objects.filter(batch_number='BAD-DATES').exists())

    def test_batch_number_is_unique_per_medicine(self):
        self.add_batch('DUPLICATE', 10, self.today + timedelta(days=90))
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('stock_batch_create', args=[self.medicine.pk]),
            {
                'batch_number': 'DUPLICATE',
                'received_on': self.today.isoformat(),
                'expires_on': (self.today + timedelta(days=90)).isoformat(),
                'quantity_received': 5,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('batch_number', response.context['form'].errors)
        self.assertEqual(StockBatch.objects.filter(batch_number='DUPLICATE').count(), 1)

    def test_low_stock_uses_unexpired_quantity_and_inclusive_threshold(self):
        self.add_batch('EXPIRED-001', 100, self.today - timedelta(days=1))
        self.add_batch('CURRENT-001', 5, self.today + timedelta(days=90))
        self.client.force_login(self.admin)

        response = self.client.get(reverse('inventory_home'), {'status': 'low_stock'})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Paracetamol')
        self.assertContains(response, 'Low stock')
        self.assertEqual(response.context['medicines'].get().available_stock, 5)
        self.assertEqual(response.context['low_stock_count'], 1)

    def test_near_expiry_window_is_inclusive_and_excludes_empty_batches(self):
        self.add_batch('EXPIRES-TODAY', 2, self.today)
        self.add_batch('EXPIRES-DAY-30', 3, self.today + timedelta(days=30))
        self.add_batch('EMPTY-NEAR', 4, self.today + timedelta(days=5), remaining=0)
        self.add_batch('EXPIRED', 6, self.today - timedelta(days=1))
        self.client.force_login(self.worker)

        response = self.client.get(reverse('inventory_home'))

        self.assertEqual(response.context['near_expiry_count'], 2)
        self.assertEqual(response.context['expired_batch_count'], 1)
        self.assertContains(response, 'Near expiry')
        self.assertContains(response, 'Expired')

    def test_deactivating_medicine_preserves_stock_batches(self):
        batch = self.add_batch('KEEP-001', 10, self.today + timedelta(days=90))
        self.client.force_login(self.admin)
        response = self.client.post(reverse('medicine_deactivate', args=[self.medicine.pk]))

        self.medicine.refresh_from_db()
        self.assertRedirects(response, reverse('inventory_home'))
        self.assertFalse(self.medicine.is_active)
        self.assertTrue(StockBatch.objects.filter(pk=batch.pk).exists())


class DispensingFeatureTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.admin = CustomUser.objects.create_user(
            username='dispense-admin@example.com',
            email='dispense-admin@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.ADMIN,
        )
        self.worker = CustomUser.objects.create_user(
            username='dispense-worker@example.com',
            email='dispense-worker@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.HEALTH_WORKER,
        )
        self.other_worker = CustomUser.objects.create_user(
            username='dispense-other@example.com',
            email='dispense-other@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.HEALTH_WORKER,
        )
        category = MedicineCategory.objects.create(name='Dispensing Medicines')
        self.medicine = Medicine.objects.create(
            category=category,
            code='DISP-001',
            generic_name='Amoxicillin',
            form='Capsule',
            strength='500 mg',
            dispensing_unit='capsule',
            low_stock_threshold=2,
        )
        self.second_medicine = Medicine.objects.create(
            category=category,
            code='DISP-002',
            generic_name='Paracetamol',
            form='Tablet',
            strength='500 mg',
            dispensing_unit='tablet',
        )
        self.patient = Patient.objects.create(
            first_name='Liza',
            last_name='Gomez',
            birth_date=timezone.localdate() - timedelta(days=9000),
            sex='FEMALE',
            address='Cebu City',
            created_by=self.worker,
        )
        self.visit = PatientVisit.objects.create(
            patient=self.patient,
            visit_date=self.today,
            purpose='CONSULTATION',
            created_by=self.worker,
        )
        self.other_patient = Patient.objects.create(
            first_name='Mario',
            last_name='Tan',
            birth_date=timezone.localdate() - timedelta(days=10000),
            sex='MALE',
            address='Cebu City',
            created_by=self.other_worker,
        )
        self.other_visit = PatientVisit.objects.create(
            patient=self.other_patient,
            visit_date=self.today,
            purpose='MEDICINE',
            created_by=self.other_worker,
        )

    def add_batch(self, medicine, batch_number, quantity, expires_on):
        return StockBatch.objects.create(
            medicine=medicine,
            batch_number=batch_number,
            received_on=self.today - timedelta(days=30),
            expires_on=expires_on,
            quantity_received=quantity,
            created_by=self.worker,
        )

    def dispense_data(self, visit, lines, notes='Staff-entered dispensing note'):
        data = {
            'visit': visit.pk,
            'notes': notes,
            'form-TOTAL_FORMS': len(lines),
            'form-INITIAL_FORMS': 0,
            'form-MIN_NUM_FORMS': 1,
            'form-MAX_NUM_FORMS': 1000,
        }
        for index, line in enumerate(lines):
            data[f'form-{index}-medicine'] = line['medicine'].pk
            data[f'form-{index}-quantity_requested'] = line['quantity']
            data[f'form-{index}-directions'] = line.get('directions', '')
        return data

    def test_health_worker_dispenses_by_earliest_expiry_across_batches(self):
        later_batch = self.add_batch(
            self.medicine,
            'LATER-EXPIRY',
            5,
            self.today + timedelta(days=30),
        )
        earlier_batch = self.add_batch(
            self.medicine,
            'EARLIER-EXPIRY',
            3,
            self.today + timedelta(days=5),
        )
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('dispense_create'),
            self.dispense_data(self.visit, [{
                'medicine': self.medicine,
                'quantity': 6,
                'directions': 'Use as directed by health staff.',
            }]),
        )

        transaction = DispenseTransaction.objects.get()
        line = DispenseLine.objects.get(transaction=transaction)
        allocations = list(line.allocations.select_related('stock_batch'))
        earlier_batch.refresh_from_db()
        later_batch.refresh_from_db()
        self.assertRedirects(response, reverse('dispense_detail', args=[transaction.pk]))
        self.assertEqual(transaction.recorded_by, self.worker)
        self.assertEqual(transaction.visit, self.visit)
        self.assertEqual(line.quantity_requested, 6)
        self.assertEqual(line.directions, 'Use as directed by health staff.')
        self.assertEqual(
            [(item.stock_batch.batch_number, item.quantity) for item in allocations],
            [('EARLIER-EXPIRY', 3), ('LATER-EXPIRY', 3)],
        )
        self.assertEqual(earlier_batch.quantity_remaining, 0)
        self.assertEqual(later_batch.quantity_remaining, 2)

    def test_one_transaction_can_include_multiple_medicines(self):
        self.add_batch(self.medicine, 'AMOX-MULTI', 10, self.today + timedelta(days=60))
        self.add_batch(self.second_medicine, 'PARA-MULTI', 12, self.today + timedelta(days=90))
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('dispense_create'),
            self.dispense_data(self.other_visit, [
                {'medicine': self.medicine, 'quantity': 2},
                {'medicine': self.second_medicine, 'quantity': 4},
            ]),
        )

        transaction = DispenseTransaction.objects.get()
        self.assertRedirects(response, reverse('dispense_detail', args=[transaction.pk]))
        self.assertEqual(transaction.lines.count(), 2)
        self.assertEqual(transaction.visit, self.other_visit)
        self.assertEqual(transaction.recorded_by, self.admin)

    def test_insufficient_stock_rolls_back_all_medicines(self):
        first_batch = self.add_batch(
            self.medicine,
            'AMOX-ROLLBACK',
            10,
            self.today + timedelta(days=60),
        )
        second_batch = self.add_batch(
            self.second_medicine,
            'PARA-ROLLBACK',
            1,
            self.today + timedelta(days=90),
        )
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('dispense_create'),
            self.dispense_data(self.visit, [
                {'medicine': self.medicine, 'quantity': 2},
                {'medicine': self.second_medicine, 'quantity': 3},
            ]),
        )

        first_batch.refresh_from_db()
        second_batch.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Not enough unexpired stock')
        self.assertEqual(DispenseTransaction.objects.count(), 0)
        self.assertEqual(DispenseLine.objects.count(), 0)
        self.assertEqual(StockAllocation.objects.count(), 0)
        self.assertEqual(first_batch.quantity_remaining, 10)
        self.assertEqual(second_batch.quantity_remaining, 1)

    def test_expired_stock_is_not_eligible_for_dispensing(self):
        batch = self.add_batch(
            self.medicine,
            'EXPIRED-DISPENSE',
            10,
            self.today - timedelta(days=1),
        )
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('dispense_create'),
            self.dispense_data(self.visit, [{
                'medicine': self.medicine,
                'quantity': 1,
            }]),
        )

        batch.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['line_formset'].errors[0]['medicine'])
        self.assertEqual(DispenseTransaction.objects.count(), 0)
        self.assertEqual(batch.quantity_remaining, 10)

    def test_worker_cannot_dispense_against_another_workers_visit(self):
        self.add_batch(self.medicine, 'OTHER-VISIT', 10, self.today + timedelta(days=60))
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('dispense_create'),
            self.dispense_data(self.other_visit, [{
                'medicine': self.medicine,
                'quantity': 1,
            }]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['transaction_form'].errors['visit'])
        self.assertEqual(DispenseTransaction.objects.count(), 0)

    def test_inactive_patient_cannot_receive_a_dispense(self):
        self.add_batch(self.medicine, 'INACTIVE-PATIENT', 10, self.today + timedelta(days=60))
        self.patient.is_active = False
        self.patient.save(update_fields=['is_active'])
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('dispense_create'),
            self.dispense_data(self.visit, [{
                'medicine': self.medicine,
                'quantity': 1,
            }]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['transaction_form'].errors['visit'])
        self.assertEqual(DispenseTransaction.objects.count(), 0)

    def test_duplicate_medicine_lines_are_rejected(self):
        self.add_batch(self.medicine, 'DUP-LINE', 10, self.today + timedelta(days=60))
        self.client.force_login(self.worker)

        response = self.client.post(
            reverse('dispense_create'),
            self.dispense_data(self.visit, [
                {'medicine': self.medicine, 'quantity': 1},
                {'medicine': self.medicine, 'quantity': 2},
            ]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['line_formset'].non_form_errors())
        self.assertEqual(DispenseTransaction.objects.count(), 0)

    def test_worker_cannot_view_another_workers_dispense(self):
        batch = self.add_batch(self.medicine, 'PRIVATE-LOG', 5, self.today + timedelta(days=60))
        transaction = DispenseTransaction.objects.create(
            visit=self.other_visit,
            recorded_by=self.admin,
        )
        line = DispenseLine.objects.create(
            transaction=transaction,
            medicine=self.medicine,
            quantity_requested=1,
        )
        batch.quantity_remaining -= 1
        batch.save(update_fields=['quantity_remaining'])
        StockAllocation.objects.create(
            dispense_line=line,
            stock_batch=batch,
            quantity=1,
        )
        self.client.force_login(self.worker)

        response = self.client.get(reverse('dispense_detail', args=[transaction.pk]))

        self.assertEqual(response.status_code, 404)

    def test_visit_with_dispensing_history_cannot_be_deleted(self):
        batch = self.add_batch(
            self.medicine,
            'PRESERVED-VISIT',
            5,
            self.today + timedelta(days=60),
        )
        dispense = DispenseTransaction.objects.create(
            visit=self.visit,
            recorded_by=self.worker,
        )
        line = DispenseLine.objects.create(
            transaction=dispense,
            medicine=self.medicine,
            quantity_requested=1,
        )
        batch.quantity_remaining -= 1
        batch.save(update_fields=['quantity_remaining'])
        StockAllocation.objects.create(
            dispense_line=line,
            stock_batch=batch,
            quantity=1,
        )
        self.client.force_login(self.worker)

        response = self.client.post(reverse('visit_delete', args=[self.visit.pk]))

        self.assertRedirects(response, reverse('visit_detail', args=[self.visit.pk]))
        self.assertTrue(PatientVisit.objects.filter(pk=self.visit.pk).exists())
        self.assertTrue(DispenseTransaction.objects.filter(pk=dispense.pk).exists())


class InventoryReportsTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.admin = CustomUser.objects.create_user(
            username='reports-admin@example.com',
            email='reports-admin@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.ADMIN,
        )
        self.worker = CustomUser.objects.create_user(
            username='reports-worker@example.com',
            email='reports-worker@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.HEALTH_WORKER,
        )
        self.other_worker = CustomUser.objects.create_user(
            username='reports-other@example.com',
            email='reports-other@example.com',
            password='ValidPass123!',
            role='HEALTH_WORKER',
        )
        category = MedicineCategory.objects.create(name='Report Category')
        self.medicine = Medicine.objects.create(
            category=category,
            code='REPORT-001',
            generic_name='Zinc Sulfate',
            form='Tablet',
            strength='20 mg',
            dispensing_unit='tablet',
            low_stock_threshold=10,
        )
        self.patient = Patient.objects.create(
            first_name='Cora',
            last_name='Villanueva',
            birth_date=self.today - timedelta(days=8000),
            sex='FEMALE',
            address='Cebu City',
            created_by=self.worker,
        )
        self.visit = PatientVisit.objects.create(
            patient=self.patient,
            visit_date=self.today,
            purpose='CONSULTATION',
            created_by=self.worker,
        )
        self.other_patient = Patient.objects.create(
            first_name='Dante',
            last_name='Ramos',
            birth_date=self.today - timedelta(days=10000),
            sex='MALE',
            address='Cebu City',
            created_by=self.other_worker,
        )
        self.other_visit = PatientVisit.objects.create(
            patient=self.other_patient,
            visit_date=self.today,
            purpose='VACCINATION',
            created_by=self.other_worker,
        )

    def test_monthly_visit_counts_follow_user_record_access(self):
        self.client.force_login(self.worker)
        worker_response = self.client.get(reverse('report_home'))
        self.client.force_login(self.admin)
        admin_response = self.client.get(reverse('report_home'))

        self.assertContains(worker_response, 'visit-purpose-chart')
        self.assertEqual(worker_response.context['visit_count'], 1)
        self.assertEqual(admin_response.context['visit_count'], 2)
        self.assertEqual(
            worker_response.context['visit_purpose_rows'],
            [{'purpose': 'Consultation', 'total': 1, 'chart_percent': 100}],
        )

    def test_month_filter_is_applied_to_visits_and_dispensing(self):
        self.client.force_login(self.admin)
        previous_month = self.today.replace(day=1) - timedelta(days=1)
        response = self.client.get(
            reverse('report_home'),
            {'month': previous_month.strftime('%Y-%m')},
        )
        self.assertEqual(response.context['month_value'], previous_month.strftime('%Y-%m'))
        self.assertEqual(response.context['visit_count'], 0)

    def test_dispensing_report_groups_quantities_by_medicine_visit_and_staff(self):
        batch = StockBatch.objects.create(
            medicine=self.medicine,
            batch_number='REPORT-DISPENSE',
            received_on=self.today - timedelta(days=10),
            expires_on=self.today + timedelta(days=60),
            quantity_received=20,
            created_by=self.worker,
        )
        dispense = DispenseTransaction.objects.create(
            visit=self.visit,
            recorded_by=self.worker,
        )
        line = DispenseLine.objects.create(
            transaction=dispense,
            medicine=self.medicine,
            quantity_requested=3,
        )
        batch.quantity_remaining -= 3
        batch.save(update_fields=['quantity_remaining'])
        StockAllocation.objects.create(
            dispense_line=line,
            stock_batch=batch,
            quantity=3,
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('report_home'))

        self.assertEqual(response.context['dispense_transaction_count'], 1)
        self.assertEqual(len(response.context['dispensing_summary']), 1)
        self.assertEqual(response.context['dispensing_summary'][0]['quantity'], 3)
        self.assertEqual(response.context['dispensing_summary'][0]['patient'], 'Villanueva, Cora')

    def test_inventory_report_excludes_expired_units_and_separates_expiry_lists(self):
        near_batch = StockBatch.objects.create(
            medicine=self.medicine,
            batch_number='REPORT-NEAR',
            received_on=self.today - timedelta(days=10),
            expires_on=self.today + timedelta(days=30),
            quantity_received=5,
            created_by=self.worker,
        )
        expired_batch = StockBatch.objects.create(
            medicine=self.medicine,
            batch_number='REPORT-EXPIRED',
            received_on=self.today - timedelta(days=20),
            expires_on=self.today - timedelta(days=1),
            quantity_received=50,
            created_by=self.worker,
        )
        near_batch.quantity_remaining = 5
        near_batch.save(update_fields=['quantity_remaining'])
        expired_batch.quantity_remaining = 50
        expired_batch.save(update_fields=['quantity_remaining'])
        self.client.force_login(self.admin)

        response = self.client.get(reverse('report_home'))

        medicine = response.context['inventory'].get(pk=self.medicine.pk)
        self.assertEqual(medicine.available_stock, 5)
        self.assertIn(near_batch, response.context['near_expiry_batches'])
        self.assertIn(expired_batch, response.context['expired_batches'])
        self.assertIn(self.medicine, response.context['low_stock_medicines'])

    def test_invalid_month_uses_current_month_with_a_message(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('report_home'), {'month': 'not-a-month'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['month_error'])
        self.assertEqual(response.context['month_value'], self.today.strftime('%Y-%m'))
