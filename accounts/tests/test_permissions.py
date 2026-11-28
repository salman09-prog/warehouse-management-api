
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase

from accounts.models import User

from accounts.permissions import (
    IsAdmin,
    IsAuditorOrAdmin,
    IsTechnicianOrAdmin,
)


class WarehouseRolePermissionTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = User.objects.create_user(
            username="test_admin",
            password="test-password-123",
            role=User.Role.ADMIN,
        )

        cls.auditor = User.objects.create_user(
            username="test_auditor",
            password="test-password-123",
            role=User.Role.AUDITOR,
        )

        cls.technician = User.objects.create_user(
            username="test_technician",
            password="test-password-123",
            role=User.Role.TECHNICIAN,
        )

    def has_permission(self, permission_class, user):

        permission = permission_class()

        return permission.has_permission(
            request=type(
                "Request",
                (),
                {"user": user},
            )(),
            view=None,
        )

    def test_admin_has_all_application_permissions(self):

        self.assertTrue(
            self.has_permission(IsAdmin, self.admin)
        )

        self.assertTrue(
            self.has_permission(IsTechnicianOrAdmin, self.admin)
        )

        self.assertTrue(
            self.has_permission(IsAuditorOrAdmin, self.admin)
        )

    def test_technician_can_perform_stock_operations_only(self):

        self.assertFalse(
            self.has_permission(IsAdmin, self.technician)
        )

        self.assertTrue(
            self.has_permission(IsTechnicianOrAdmin, self.technician)
        )

        self.assertFalse(
            self.has_permission(IsAuditorOrAdmin, self.technician)
        )

    def test_auditor_can_access_auditor_features_only(self):

        self.assertFalse(
            self.has_permission(IsAdmin, self.auditor)
        )

        self.assertFalse(
            self.has_permission(IsTechnicianOrAdmin, self.auditor)
        )

        self.assertTrue(
            self.has_permission(IsAuditorOrAdmin, self.auditor)
        )

    def test_anonymous_user_is_denied_everywhere(self):

        anonymous_user = AnonymousUser()

        for permission_class in (
            IsAdmin,
            IsTechnicianOrAdmin,
            IsAuditorOrAdmin,
        ):
            with self.subTest(permission=permission_class.__name__):

                self.assertFalse(
                    self.has_permission(
                        permission_class,
                        anonymous_user,
                    )
                )

    def test_inactive_user_is_denied(self):

        self.technician.is_active = False

        self.technician.save(
            update_fields=["is_active"]
        )

        for permission_class in (
            IsAdmin,
            IsTechnicianOrAdmin,
            IsAuditorOrAdmin,
        ):
            with self.subTest(permission=permission_class.__name__):

                self.assertFalse(
                    self.has_permission(
                        permission_class,
                        self.technician,
                    )
                )

    def test_permission_uses_updated_database_role(self):

        self.assertTrue(
            self.has_permission(
                IsTechnicianOrAdmin,
                self.technician,
            )
        )

        self.technician.role = User.Role.AUDITOR

        self.technician.save(
            update_fields=["role"]
        )

        self.technician.refresh_from_db()

        self.assertFalse(
            self.has_permission(
                IsTechnicianOrAdmin,
                self.technician,
            )
        )

        self.assertTrue(
            self.has_permission(
                IsAuditorOrAdmin,
                self.technician,
            )
        )
