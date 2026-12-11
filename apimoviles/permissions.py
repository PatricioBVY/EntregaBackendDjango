from rest_framework.permissions import BasePermission


class IsStaffOrPublicCreate(BasePermission):
    def has_permission(self, request, view):
        if request.method in ('POST', 'OPTIONS'):
            return True
        return bool(request.user and request.user.is_staff)
