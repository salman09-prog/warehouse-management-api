
from rest_framework.permissions import BasePermission

from .models import User


class RolePermission(BasePermission):
    """
    Base permission class for warehouse application roles.

    Subclasses must define their allowed_roles.
    """

    allowed_roles = ()

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):

        user = getattr(request, "user", None)

        return bool(
            user is not None
            and getattr(user, "is_authenticated", False)
            and getattr(user, "is_active", False)
            and getattr(user, "role", None) in self.allowed_roles
        )


class IsAdmin(RolePermission):
    """
    Only application administrators can access the resource.
    """

    allowed_roles = (
        User.Role.ADMIN,
    )

    message = "Administrator access required."


class IsTechnicianOrAdmin(RolePermission):
    """
    Technicians and administrators can perform stock operations.
    """

    allowed_roles = (
        User.Role.TECHNICIAN,
        User.Role.ADMIN,
    )

    message = "Technician or administrator access required."


class IsAuditorOrAdmin(RolePermission):
    """
    Auditors and administrators can access auditor functionality.
    """

    allowed_roles = (
        User.Role.AUDITOR,
        User.Role.ADMIN,
    )

    message = "Auditor or administrator access required."
