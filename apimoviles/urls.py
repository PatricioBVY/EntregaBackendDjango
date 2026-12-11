from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from .views import (
    HistoriaExitoViewSet,
    ProductoViewSet,
    ProgramaViewSet,
    RegistroInteresViewSet,
    RegistroUsuarioView,
    UsuarioActualView,
)

router = DefaultRouter()
router.register('productos', ProductoViewSet, basename='producto')
router.register('programas', ProgramaViewSet, basename='programa')
router.register('historias-exito', HistoriaExitoViewSet, basename='historia-exito')
router.register('registros-interes', RegistroInteresViewSet, basename='registro-interes')

urlpatterns = [
    path('auth/registro/', RegistroUsuarioView.as_view(), name='registro-usuario'),
    path('auth/token/', obtain_auth_token, name='obtener-token'),
    path('auth/yo/', UsuarioActualView.as_view(), name='usuario-actual'),
    path('', include(router.urls)),
]
