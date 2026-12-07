from rest_framework import permissions

from accounts.demo import is_demo_account
from accounts.models import User
from accounts.permissions import is_admin


def can_manage_event(user, event):
    return bool(user and user.is_authenticated and (is_admin(user) or event.organizer == user))


def can_manage_events(user):
    if not (user and user.is_authenticated):
        return False
    return user.role == User.Role.ORGANIZER or is_admin(user)


class IsOrganizerOrAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True

        return can_manage_events(request.user)

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            if obj.is_active:
                return True

            return can_manage_event(request.user, obj) or bool(
                request.user.is_authenticated
                and obj.registrations.filter(user=request.user).exists()
            )

        return can_manage_event(request.user, obj)


class DemoAccountsCannotUpload(permissions.BasePermission):
    message = "Demo accounts cannot upload files."

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS or not is_demo_account(request.user):
            return True
        return not request.FILES


class IsOrganizerOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return can_manage_events(request.user)
