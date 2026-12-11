from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CartItemAddView,
    CartItemDetailView,
    CartView,
    CheckoutView,
    LoginView,
    OrderHistoryView,
    ProductViewSet,
    RefreshView,
    RegisterView,
    UserPermissionsView,
    UserViewSet,
)

router = DefaultRouter()
router.register('products', ProductViewSet, basename='farmacia-product')
router.register('users', UserViewSet, basename='farmacia-user')

urlpatterns = [
    path('auth/register/', RegisterView.as_view(), name='farmacia-register'),
    path('auth/login/', LoginView.as_view(), name='farmacia-login'),
    path('auth/refresh/', RefreshView.as_view(), name='farmacia-refresh'),
    path('cart/', CartView.as_view(), name='farmacia-cart'),
    path('cart/items/', CartItemAddView.as_view(), name='farmacia-cart-item-add'),
    path('cart/items/<int:pk>/', CartItemDetailView.as_view(), name='farmacia-cart-item-detail'),
    path('cart/checkout/', CheckoutView.as_view(), name='farmacia-cart-checkout'),
    path('orders/', OrderHistoryView.as_view(), name='farmacia-order-history'),
    path('users/<int:id>/permissions/', UserPermissionsView.as_view(), name='farmacia-user-permissions'),
    path('', include(router.urls)),
]
