
import os
from io import BytesIO
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.files.storage import FileSystemStorage, storages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.templatetags.static import static
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import CustomUser


class AccountFeatureTests(TestCase):

    def setUp(self):
        self.admin = CustomUser.objects.create_user(
            username='admin@example.com',
            email='admin@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.ADMIN
        )

        self.health_worker = CustomUser.objects.create_user(
            username='worker@example.com',
            email='worker@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.HEALTH_WORKER
        )

    def test_login_page_uses_email_as_username(self):
        response = self.client.get(reverse('login'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'href="{reverse("home")}"')
        self.assertContains(response, 'Username:')
        self.assertNotContains(response, 'name="username" type="text"')

    def test_account_management_pages_have_safe_parent_back_buttons(self):
        self.client.force_login(self.admin)
        staff_page = self.client.get(reverse('staff_create'))
        self.assertContains(staff_page, f'href="{reverse("admin_dashboard")}"')

        profile = self.client.get(reverse('profile'))
        self.assertContains(profile, f'href="{reverse("admin_dashboard")}"')

        profile_edit = self.client.get(reverse('profile_edit'))
        self.assertContains(profile_edit, f'href="{reverse("profile")}"')

    def test_admin_can_create_health_worker_account(self):
        self.client.force_login(self.admin)

        response = self.client.post(reverse('staff_create'), {
            'email': 'newworker@example.com',
            'first_name': 'New',
            'last_name': 'Worker',
            'contact_number': '09123456789',
            'role': CustomUser.Role.HEALTH_WORKER,
            'password1': 'GoodPassword123!',
            'password2': 'GoodPassword123!',
        })

        self.assertRedirects(response, reverse('admin_dashboard'))

        user = CustomUser.objects.get(email='newworker@example.com')

        self.assertEqual(user.username, 'newworker@example.com')
        self.assertEqual(user.role, CustomUser.Role.HEALTH_WORKER)
        self.assertTrue(user.check_password('GoodPassword123!'))
        self.assertNotEqual(user.password, 'GoodPassword123!')

    def test_health_worker_cannot_create_accounts(self):
        self.client.force_login(self.health_worker)

        response = self.client.get(reverse('staff_create'))

        self.assertEqual(response.status_code, 403)

    def test_account_creation_requires_login(self):
        response = self.client.get(reverse('staff_create'))

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("staff_create")}'
        )

    def test_health_worker_cannot_access_admin_dashboard(self):
        self.client.force_login(self.health_worker)

        response = self.client.get(reverse('admin_dashboard'))

        self.assertRedirects(
            response,
            reverse('health_worker_dashboard')
        )

    def test_admin_cannot_access_health_worker_dashboard(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('health_worker_dashboard'))

        self.assertRedirects(
            response,
            reverse('admin_dashboard')
        )

    def test_profile_requires_login(self):
        response = self.client.get(reverse('profile'))

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("profile")}'
        )

    def test_user_can_update_own_profile(self):
        self.client.force_login(self.health_worker)

        response = self.client.post(reverse('profile_edit'), {
            'first_name': 'Updated',
            'last_name': 'Worker',
            'email': 'updated@example.com',
            'contact_number': '09112223333',
        })

        self.assertRedirects(response, reverse('profile'))

        self.health_worker.refresh_from_db()

        self.assertEqual(self.health_worker.first_name, 'Updated')
        self.assertEqual(self.health_worker.last_name, 'Worker')
        self.assertEqual(self.health_worker.email, 'updated@example.com')
        self.assertEqual(self.health_worker.username, 'updated@example.com')
        self.assertEqual(self.health_worker.contact_number, '09112223333')

    def test_user_can_log_in_with_email(self):
        response = self.client.post(reverse('login'), {
            'username': 'worker@example.com',
            'password': 'ValidPass123!',
        })

        self.assertRedirects(
            response,
            reverse('health_worker_dashboard')
        )

    def test_logout_ends_session(self):
        self.client.force_login(self.health_worker)

        response = self.client.post(reverse('logout'))

        self.assertRedirects(response, reverse('login'))

        response = self.client.get(reverse('profile'))

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("profile")}'
        )


class ProfilePictureFeatureTests(TestCase):
    """Exercise profile pictures without writing to the configured S3 bucket."""

    def setUp(self):
        self.media_directory = TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)

        test_storages = settings.STORAGES.copy()
        test_storages['default'] = {
            'BACKEND': 'django.core.files.storage.FileSystemStorage',
        }
        storage_settings = override_settings(
            STORAGES=test_storages,
            MEDIA_ROOT=self.media_directory.name,
        )
        storage_settings.enable()
        self.addCleanup(storage_settings.disable)

        # Keep this assertion so the tests fail safely if they ever use S3.
        self.assertIsInstance(storages['default'], FileSystemStorage)

        self.admin = CustomUser.objects.create_user(
            username='picture-admin@example.com',
            email='picture-admin@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.ADMIN,
        )
        self.health_worker = CustomUser.objects.create_user(
            username='picture-worker@example.com',
            email='picture-worker@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.HEALTH_WORKER,
        )
        self.other_worker = CustomUser.objects.create_user(
            username='other-picture-worker@example.com',
            email='other-picture-worker@example.com',
            password='ValidPass123!',
            role=CustomUser.Role.HEALTH_WORKER,
        )

    @staticmethod
    def make_image_upload(filename='avatar.png', image_format='PNG', large=False):
        image_buffer = BytesIO()
        if large:
            # Random pixels keep the valid PNG larger than the 2 MB limit.
            image = Image.frombytes(
                'RGB',
                (1024, 1024),
                os.urandom(1024 * 1024 * 3),
            )
            image.save(image_buffer, format='PNG', optimize=False)
        else:
            Image.new('RGB', (32, 32), color=(25, 120, 80)).save(
                image_buffer,
                format=image_format,
            )

        return SimpleUploadedFile(
            filename,
            image_buffer.getvalue(),
            content_type=f'image/{image_format.lower()}',
        )

    def edit_profile(self, user, uploaded_image=None, extra_data=None):
        self.client.force_login(user)
        data = {
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email,
            'contact_number': user.contact_number or '',
        }
        if extra_data:
            data.update(extra_data)
        if uploaded_image:
            data['profile_picture'] = uploaded_image
        return self.client.post(reverse('profile_edit'), data)

    def assert_picture_is_stored(self, user):
        user.refresh_from_db()
        self.assertTrue(user.profile_picture.name)
        self.assertTrue(
            user.profile_picture.storage.exists(user.profile_picture.name)
        )

    def test_admin_can_upload_jpg_profile_picture(self):
        response = self.edit_profile(
            self.admin,
            self.make_image_upload('admin-photo.jpg', 'JPEG'),
        )

        self.assertRedirects(response, reverse('profile'))
        self.assert_picture_is_stored(self.admin)
        self.assertTrue(self.admin.profile_picture.name.endswith('.jpg'))

    def test_health_worker_can_upload_png_profile_picture(self):
        response = self.edit_profile(
            self.health_worker,
            self.make_image_upload('worker-photo.png', 'PNG'),
        )

        self.assertRedirects(response, reverse('profile'))
        self.assert_picture_is_stored(self.health_worker)
        self.assertTrue(self.health_worker.profile_picture.name.endswith('.png'))

    def test_user_can_replace_existing_profile_picture(self):
        self.edit_profile(
            self.health_worker,
            self.make_image_upload('original.png', 'PNG'),
        )
        self.assert_picture_is_stored(self.health_worker)
        old_name = self.health_worker.profile_picture.name
        old_storage = self.health_worker.profile_picture.storage

        response = self.edit_profile(
            self.health_worker,
            self.make_image_upload('replacement.jpg', 'JPEG'),
        )

        self.assertRedirects(response, reverse('profile'))
        self.assert_picture_is_stored(self.health_worker)
        self.assertNotEqual(self.health_worker.profile_picture.name, old_name)
        self.assertFalse(old_storage.exists(old_name))

    def test_user_can_remove_profile_picture(self):
        self.edit_profile(
            self.health_worker,
            self.make_image_upload('to-remove.png', 'PNG'),
        )
        self.assert_picture_is_stored(self.health_worker)
        old_name = self.health_worker.profile_picture.name
        old_storage = self.health_worker.profile_picture.storage

        response = self.edit_profile(
            self.health_worker,
            extra_data={'profile_picture-clear': 'on'},
        )

        self.assertRedirects(response, reverse('profile'))
        self.health_worker.refresh_from_db()
        self.assertFalse(self.health_worker.profile_picture)
        self.assertFalse(old_storage.exists(old_name))

    def test_profile_uses_default_avatar_without_uploaded_picture(self):
        self.client.force_login(self.health_worker)

        response = self.client.get(reverse('profile'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, static('images/default-avatar.svg'))

    def test_image_larger_than_two_mb_is_rejected(self):
        upload = self.make_image_upload('too-large.png', large=True)
        self.assertGreater(len(upload), 2 * 1024 * 1024)

        response = self.edit_profile(self.health_worker, upload)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors['profile_picture'])
        self.health_worker.refresh_from_db()
        self.assertFalse(self.health_worker.profile_picture)

    def test_unsupported_image_extension_is_rejected(self):
        # Use valid PNG bytes with a GIF extension to exercise format validation.
        png_upload = self.make_image_upload('wrong-type.png', 'PNG')
        upload = SimpleUploadedFile(
            'wrong-type.gif',
            png_upload.read(),
            content_type='image/gif',
        )

        response = self.edit_profile(self.health_worker, upload)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors['profile_picture'])
        self.health_worker.refresh_from_db()
        self.assertFalse(self.health_worker.profile_picture)

    def test_profile_edit_cannot_change_another_users_picture(self):
        self.client.force_login(self.health_worker)

        response = self.client.post(
            reverse('profile_edit'),
            {
                'first_name': self.health_worker.first_name,
                'last_name': self.health_worker.last_name,
                'email': self.health_worker.email,
                'contact_number': '',
                'user_id': self.other_worker.pk,
                'profile_picture': self.make_image_upload('own-picture.png'),
            },
        )

        self.assertRedirects(response, reverse('profile'))
        self.assert_picture_is_stored(self.health_worker)
        self.other_worker.refresh_from_db()
        self.assertFalse(self.other_worker.profile_picture)

    def test_admin_can_create_health_worker_with_optional_picture(self):
        self.client.force_login(self.admin)

        response = self.client.post(reverse('staff_create'), {
            'email': 'staff-picture@example.com',
            'first_name': 'Staff',
            'last_name': 'Picture',
            'contact_number': '09123456789',
            'role': CustomUser.Role.HEALTH_WORKER,
            'password1': 'GoodPassword123!',
            'password2': 'GoodPassword123!',
            'profile_picture': self.make_image_upload('staff-picture.png'),
        })

        self.assertRedirects(response, reverse('admin_dashboard'))
        staff_user = CustomUser.objects.get(email='staff-picture@example.com')
        self.assertEqual(staff_user.role, CustomUser.Role.HEALTH_WORKER)
        self.assert_picture_is_stored(staff_user)
