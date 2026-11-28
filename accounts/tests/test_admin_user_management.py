
from django.contrib.auth import get_user_model

from rest_framework import status
from rest_framework.test import APITestCase


User = get_user_model()


class AdminUserManagementTests(APITestCase):

    def setUp(self):

        self.admin = User.objects.create_user(
            username="test_admin",
            password="Initial-Admin-Password-2026!",
            role=User.Role.ADMIN,
        )

        self.auditor = User.objects.create_user(
            username="test_auditor",
            password="Initial-Auditor-Password-2026!",
            role=User.Role.AUDITOR,
        )

        self.technician = User.objects.create_user(
            username="test_technician",
            password="Initial-Technician-Password-2026!",
            role=User.Role.TECHNICIAN,
        )

        self.users_url = "/api/admin/users/"

        self.client.force_authenticate(
            user=self.admin,
        )

    def test_admin_can_list_users(self):

        response = self.client.get(self.users_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 3)

    def test_non_admin_cannot_manage_users(self):

        for user in (self.auditor, self.technician):

            with self.subTest(role=user.role):

                self.client.force_authenticate(
                    user=user,
                )

                response = self.client.get(self.users_url)

                self.assertEqual(
                    response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )

    def test_admin_can_create_technician(self):

        response = self.client.post(
            self.users_url,
            {
                "username": "new_technician",
                "email": "technician@example.com",
                "role": User.Role.TECHNICIAN,
                "password": "Unique-New-Password-2026!",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        user = User.objects.get(
            username="new_technician",
        )

        self.assertEqual(
            user.role,
            User.Role.TECHNICIAN,
        )

        self.assertTrue(
            user.check_password(
                "Unique-New-Password-2026!"
            )
        )

        self.assertFalse(user.is_demo)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

        self.assertNotIn(
            "password",
            response.data["user"],
        )

    def test_admin_cannot_create_another_admin(self):

        response = self.client.post(
            self.users_url,
            {
                "username": "another_admin",
                "role": User.Role.ADMIN,
                "password": "Unique-New-Password-2026!",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertFalse(
            User.objects.filter(
                username="another_admin"
            ).exists()
        )

    def test_admin_can_change_user_role(self):

        response = self.client.patch(
            f"{self.users_url}{self.technician.id}/",
            {
                "role": User.Role.AUDITOR,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.technician.refresh_from_db()

        self.assertEqual(
            self.technician.role,
            User.Role.AUDITOR,
        )

    def test_admin_can_reset_another_users_password(self):

        response = self.client.post(
            f"{self.users_url}{self.auditor.id}/password/",
            {
                "password": "Reset-Password-2026-Unique!",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.auditor.refresh_from_db()

        self.assertTrue(
            self.auditor.check_password(
                "Reset-Password-2026-Unique!"
            )
        )

        self.assertFalse(
            self.auditor.check_password(
                "Initial-Auditor-Password-2026!"
            )
        )

    def test_admin_can_deactivate_user(self):

        response = self.client.delete(
            f"{self.users_url}{self.technician.id}/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.technician.refresh_from_db()

        self.assertFalse(
            self.technician.is_active
        )

        # The database record must still exist.
        self.assertTrue(
            User.objects.filter(
                pk=self.technician.pk
            ).exists()
        )

    def test_admin_cannot_deactivate_own_account(self):

        response = self.client.delete(
            f"{self.users_url}{self.admin.id}/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.admin.refresh_from_db()

        self.assertTrue(
            self.admin.is_active
        )

    def test_admin_cannot_change_own_role(self):

        response = self.client.patch(
            f"{self.users_url}{self.admin.id}/",
            {
                "role": User.Role.AUDITOR,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.admin.refresh_from_db()

        self.assertEqual(
            self.admin.role,
            User.Role.ADMIN,
        )

