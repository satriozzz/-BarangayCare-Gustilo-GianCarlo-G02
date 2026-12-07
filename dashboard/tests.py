from io import BytesIO
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import CustomUser
from .models import HealthCenterSettings


IN_MEMORY_STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}


class HealthCenterDashboardTests(TestCase):
    def setUp(self):
        self.admin = CustomUser.objects.create_user(
            username='center-admin@example.com',
            email='center-admin@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.ADMIN,
        )
        self.worker = CustomUser.objects.create_user(
            username='center-worker@example.com',
            email='center-worker@example.com',
            first_name='Active Worker',
            password='ValidPass123!',
            role=CustomUser.Role.HEALTH_WORKER,
        )

    def test_default_center_details_appear_on_both_dashboards(self):
        for user, dashboard_name in (
            (self.admin, 'admin_dashboard'),
            (self.worker, 'health_worker_dashboard'),
        ):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(reverse(dashboard_name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'Barangay Health Center')
                self.assertContains(response, 'Your Barangay, Your Municipality/City, Your Province')
                if user == self.admin:
                    self.assertContains(response, 'admin-healthcare-icon')
                    self.assertNotContains(response, 'admin-welcome-avatar')

        self.assertFalse(HealthCenterSettings.objects.exists())

    def test_admin_saves_system_wide_center_details_seen_by_both_roles(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('health_center_settings'), {
            'name': 'Mabolo Health Center',
            'barangay': 'Mabolo',
            'municipality': 'Cebu City',
            'province': 'Cebu',
            'logo': '',
        })
        self.assertRedirects(response, reverse('health_center_settings'))

        settings = HealthCenterSettings.objects.get(pk=1)
        self.assertEqual(settings.full_location, 'Mabolo, Cebu City, Cebu')
        for user, dashboard_name in (
            (self.admin, 'admin_dashboard'),
            (self.worker, 'health_worker_dashboard'),
        ):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                dashboard = self.client.get(reverse(dashboard_name))
                self.assertContains(dashboard, 'Mabolo Health Center')
                self.assertContains(dashboard, 'Mabolo, Cebu City, Cebu')
                self.assertNotContains(dashboard, 'Your Barangay')

        homepage = self.client.get(reverse('home'))
        self.assertContains(homepage, 'Mabolo Health Center')
        self.assertContains(homepage, 'Mabolo, Cebu City, Cebu')
        self.assertNotContains(homepage, 'Your Barangay')

    def test_admin_can_open_settings_from_dashboard_and_edit_named_fields(self):
        self.client.force_login(self.admin)
        dashboard = self.client.get(reverse('admin_dashboard'))
        self.assertContains(dashboard, reverse('health_center_settings'))
        self.assertContains(dashboard, 'Edit Health Center Details')

        response = self.client.get(reverse('health_center_settings'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Health Center Name')
        self.assertContains(response, 'Barangay')
        self.assertContains(response, 'Municipality/City')
        self.assertContains(response, 'Province')
        self.assertContains(response, 'Health Center Logo')

        self.assertContains(response, f'href="{reverse("admin_dashboard")}"')

    def test_only_admin_can_open_or_save_health_center_settings(self):
        self.client.force_login(self.worker)
        self.assertEqual(
            self.client.get(reverse('health_center_settings')).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse('health_center_settings'), {
                'name': 'Unauthorized change',
                'barangay': 'Nope',
                'municipality': 'Nope',
                'province': 'Nope',
            }).status_code,
            403,
        )
        self.assertFalse(HealthCenterSettings.objects.exists())

    def test_settings_page_requires_login_and_is_not_linked_for_health_workers(self):
        response = self.client.get(reverse('health_center_settings'))
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('health_center_settings')}",
        )

        self.client.force_login(self.worker)
        dashboard = self.client.get(reverse('health_worker_dashboard'))
        self.assertNotContains(dashboard, reverse('health_center_settings'))

    def test_admin_dashboard_shows_active_workers_and_hides_inactive_workers(self):
        inactive_worker = CustomUser.objects.create_user(
            username='inactive-center-worker@example.com',
            email='inactive-center-worker@example.com',
            first_name='Inactive Worker',
            password='ValidPass123!',
            role=CustomUser.Role.HEALTH_WORKER,
            is_active=False,
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(list(response.context['health_workers']), [self.worker])
        self.assertContains(response, 'Active Worker')
        self.assertContains(response, 'Health Worker')
        self.assertContains(response, 'default-avatar.svg')
        self.assertNotContains(response, inactive_worker.first_name)

    def test_dashboard_light_and_dark_theme_styles_are_present(self):
        css_root = Path(__file__).resolve().parents[1] / 'static' / 'css'
        shared_css = (css_root / 'style.css').read_text(encoding='utf-8')
        dashboard_css = (css_root / 'admin-dashboard.css').read_text(encoding='utf-8')

        self.assertIn('.health-worker-welcome', shared_css)
        self.assertIn(':root[data-theme="dark"] .health-center-mark', shared_css)
        self.assertIn(':root[data-theme="dark"] .status-near-expiry', shared_css)
        self.assertIn(':root[data-theme="dark"] .admin-card-patients .admin-card-icon', dashboard_css)
        self.assertIn('.admin-center-logo-hero', dashboard_css)
        self.assertIn('@media (max-width: 480px)', dashboard_css)
        self.assertIn('width: 146px;', dashboard_css)

        self.client.force_login(self.worker)
        response = self.client.get(reverse('health_worker_dashboard'))
        self.assertContains(response, 'data-theme-toggle')

    @override_settings(STORAGES=IN_MEMORY_STORAGES)
    def test_admin_can_upload_and_remove_optional_center_logo(self):
        image_bytes = BytesIO()
        Image.new('RGB', (2, 2), color='green').save(image_bytes, format='PNG')
        upload = SimpleUploadedFile(
            'center-logo.png',
            image_bytes.getvalue(),
            content_type='image/png',
        )
        self.client.force_login(self.admin)

        response = self.client.post(reverse('health_center_settings'), {
            'name': 'Mabolo Health Center',
            'barangay': 'Mabolo',
            'municipality': 'Cebu City',
            'province': 'Cebu',
            'logo': upload,
        })
        self.assertRedirects(response, reverse('health_center_settings'))
        settings = HealthCenterSettings.objects.get(pk=1)
        self.assertTrue(settings.logo)
        self.assertTrue(settings.logo.storage.exists(settings.logo.name))

        dashboard = self.client.get(reverse('admin_dashboard'))
        self.assertContains(dashboard, 'admin-center-logo-hero')
        self.assertContains(dashboard, settings.logo.url)
        self.assertNotContains(dashboard, 'admin-healthcare-icon')

        response = self.client.post(reverse('health_center_settings'), {
            'name': settings.name,
            'barangay': settings.barangay,
            'municipality': settings.municipality,
            'province': settings.province,
            'logo-clear': 'on',
        })
        self.assertRedirects(response, reverse('health_center_settings'))
        settings.refresh_from_db()
        self.assertFalse(settings.logo)

        dashboard = self.client.get(reverse('admin_dashboard'))
        self.assertContains(dashboard, 'admin-healthcare-icon')
        self.assertNotContains(dashboard, 'admin-center-logo-hero')


class PublicLandingPageTests(TestCase):
    def test_homepage_is_public_and_links_to_the_existing_login(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Better Healthcare Management, Closer to Home.')
        self.assertContains(response, reverse('login'))
        self.assertContains(response, 'Patient Records Management')
        self.assertContains(response, 'Medicine Dispensing')

    def test_login_and_role_dashboard_urls_still_work(self):
        login_response = self.client.get(reverse('login'))
        self.assertEqual(login_response.status_code, 200)

        admin = CustomUser.objects.create_user(
            username='landing-admin@example.com',
            email='landing-admin@example.com',
            role=CustomUser.Role.ADMIN,
        )
        worker = CustomUser.objects.create_user(
            username='landing-worker@example.com',
            email='landing-worker@example.com',
            role=CustomUser.Role.HEALTH_WORKER,
        )

        self.client.force_login(admin)
        self.assertEqual(
            self.client.get(reverse('admin_dashboard')).status_code,
            200,
        )

        self.client.force_login(worker)
        self.assertEqual(
            self.client.get(reverse('health_worker_dashboard')).status_code,
            200,
        )
