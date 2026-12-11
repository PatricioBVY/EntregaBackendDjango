from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from rest_framework import generics, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import HistoriaExito, Producto, Programa, RegistroInteres
from .permissions import IsStaffOrPublicCreate
from .serializers import (
    HistoriaExitoSerializer,
    ProductoSerializer,
    ProgramaSerializer,
    RegistroInteresSerializer,
    UsuarioRegistroSerializer,
    UsuarioPerfilSerializer,
    UsuarioSerializer,
)


@method_decorator(
    cache_page(settings.CACHES['catalog']['TIMEOUT'], cache='catalog'),
    name='dispatch',
)
class ProductoViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Producto.objects.all().order_by('id')
    serializer_class = ProductoSerializer
    permission_classes = (AllowAny,)


@method_decorator(
    cache_page(settings.CACHES['catalog']['TIMEOUT'], cache='catalog'),
    name='dispatch',
)
class ProgramaViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Programa.objects.all().order_by('id')
    serializer_class = ProgramaSerializer
    permission_classes = (AllowAny,)


@method_decorator(
    cache_page(settings.CACHES['catalog']['TIMEOUT'], cache='catalog'),
    name='dispatch',
)
class HistoriaExitoViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = HistoriaExito.objects.all().order_by('id')
    serializer_class = HistoriaExitoSerializer
    permission_classes = (AllowAny,)


class RegistroInteresViewSet(viewsets.ModelViewSet):
    queryset = RegistroInteres.objects.all().order_by('-fecha_creacion')
    serializer_class = RegistroInteresSerializer
    permission_classes = (IsStaffOrPublicCreate,)
    http_method_names = ('get', 'post', 'patch', 'delete', 'head', 'options')


class RegistroUsuarioView(generics.CreateAPIView):
    serializer_class = UsuarioRegistroSerializer
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {'token': token.key, 'usuario': UsuarioSerializer(user).data},
            status=201,
        )


class UsuarioActualView(APIView):
    permission_classes = (IsAuthenticated,)
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def get(self, request):
        return Response(UsuarioSerializer(request.user).data)

    def patch(self, request):
        serializer = UsuarioPerfilSerializer(
            request.user,
            data=request.data,
            partial=True,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UsuarioSerializer(user).data)
