from rest_framework.permissions import BasePermission

from .models import ROLE_ADMIN, ROLE_MODERATOR


class IsAdminOrModerator(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in (ROLE_ADMIN, ROLE_MODERATOR)
        )


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == ROLE_ADMIN
        )


class CanViewCart(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.permissions.get('ver-carrito', False)
        )


class CanPurchase(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.permissions.get('comprar', False)
        )


class CanViewOrderHistory(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.permissions.get('ver-historial', False)
        )
