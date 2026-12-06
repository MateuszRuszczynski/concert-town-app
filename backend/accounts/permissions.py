from rest_framework.permissions import BasePermission

from accounts.models import User


def is_admin(user):
    return bool(
        user.is_authenticated
        and (user.role == User.Role.ADMIN or user.is_staff or user.is_superuser)
    )


class IsAdminRoleOrStaff(BasePermission):
    def has_permission(self, request, view):
        return is_admin(request.user)
