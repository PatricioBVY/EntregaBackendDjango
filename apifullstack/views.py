from decimal import Decimal

from django.db import transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .authentication import FarmaciaJWTAuthentication
from .models import (
    ROLE_ADMIN,
    ROLE_MODERATOR,
    ROLE_USER,
    CartItem,
    FarmaciaUser,
    Order,
    OrderItem,
    Product,
)
from .pagination import StablePagination
from .permissions import (
    CanPurchase,
    CanViewCart,
    CanViewOrderHistory,
    IsAdmin,
    IsAdminOrModerator,
)
from .serializers import (
    CartItemAddSerializer,
    CartItemSerializer,
    CartItemUpdateSerializer,
    LoginSerializer,
    OrderSerializer,
    PermissionsSerializer,
    ProductSerializer,
    RegisterSerializer,
    UserSerializer,
    UserUpdateSerializer,
)


class RegisterView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def get_authenticate_header(self, request):
        return 'Bearer'

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email'].strip().lower()
        password = serializer.validated_data['password']
        try:
            user = FarmaciaUser.objects.get(email__iexact=email)
        except FarmaciaUser.DoesNotExist:
            raise AuthenticationFailed({'detail': 'Email o contraseña incorrectos.'})
        if not user.is_active:
            raise AuthenticationFailed({'detail': 'La cuenta está inactiva.'})
        if not user.check_password(password):
            raise AuthenticationFailed({'detail': 'Email o contraseña incorrectos.'})
        refresh = RefreshToken.for_user(user)
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': UserSerializer(user).data,
        })


class RefreshView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def get_authenticate_header(self, request):
        return 'Bearer'

    def post(self, request):
        refresh_value = request.data.get('refresh')
        if not refresh_value:
            raise ValidationError({'refresh': 'Este campo es obligatorio.'})
        try:
            refresh = RefreshToken(refresh_value)
            access = refresh.access_token
        except (InvalidToken, TokenError):
            raise AuthenticationFailed({'detail': 'Refresh token inválido o expirado.'})
        return Response({'access': str(access)})


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all().order_by('id')
    serializer_class = ProductSerializer
    authentication_classes = (FarmaciaJWTAuthentication,)
    pagination_class = StablePagination
    http_method_names = ('get', 'post', 'patch', 'delete', 'head', 'options')

    def get_permissions(self):
        if self.request.method == 'GET':
            return (AllowAny(),)
        return (IsAuthenticated(), IsAdminOrModerator())


class CartView(APIView):
    authentication_classes = (FarmaciaJWTAuthentication,)
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        self.check_permissions_for(request, CanViewCart)
        items = CartItem.objects.filter(user=request.user).select_related('product')
        total = sum(
            (item.product.price * item.quantity for item in items),
            Decimal('0.00'),
        )
        return Response({
            'items': CartItemSerializer(items, many=True).data,
            'total': total,
        })

    def delete(self, request):
        self.check_permissions_for(request, CanPurchase)
        CartItem.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def check_permissions_for(self, request, permission_class):
        permission = permission_class()
        if not permission.has_permission(request, self):
            raise PermissionDenied()


class CartItemAddView(APIView):
    authentication_classes = (FarmaciaJWTAuthentication,)
    permission_classes = (IsAuthenticated, CanPurchase)

    def post(self, request):
        serializer = CartItemAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.validated_data['product']
        quantity = serializer.validated_data['quantity']
        item, created = CartItem.objects.get_or_create(
            user=request.user,
            product=product,
            defaults={'quantity': quantity},
        )
        if not created:
            item.quantity += quantity
            item.save(update_fields=('quantity',))
        return Response(
            CartItemSerializer(item).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class CartItemDetailView(APIView):
    authentication_classes = (FarmaciaJWTAuthentication,)
    permission_classes = (IsAuthenticated,)

    def patch(self, request, pk):
        self.check_permissions_for(request, CanPurchase)
        item = get_object_or_404(
            CartItem.objects.select_related('product'),
            pk=pk,
            user=request.user,
        )
        serializer = CartItemUpdateSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        item = serializer.save()
        return Response(CartItemSerializer(item).data)

    def delete(self, request, pk):
        self.check_permissions_for(request, CanPurchase)
        item = get_object_or_404(CartItem, pk=pk, user=request.user)
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def check_permissions_for(self, request, permission_class):
        if not permission_class().has_permission(request, self):
            raise PermissionDenied()


class CheckoutView(APIView):
    authentication_classes = (FarmaciaJWTAuthentication,)
    permission_classes = (IsAuthenticated, CanPurchase)

    def post(self, request):
        with transaction.atomic():
            items = list(
                CartItem.objects.filter(user=request.user)
                .select_related('product')
                .select_for_update()
                .order_by('id')
            )
            if not items:
                raise ValidationError({'detail': 'El carrito está vacío.'})

            total = sum(
                (item.product.price * item.quantity for item in items),
                Decimal('0.00'),
            )
            order = Order.objects.create(user=request.user, total=total)
            OrderItem.objects.bulk_create([
                OrderItem(
                    order=order,
                    product=item.product,
                    product_name=item.product.name,
                    unit_price=item.product.price,
                    quantity=item.quantity,
                )
                for item in items
            ])
            CartItem.objects.filter(pk__in=[item.pk for item in items]).delete()

        order = Order.objects.prefetch_related('items').get(pk=order.pk)
        return Response(
            OrderSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )


class OrderHistoryView(APIView):
    authentication_classes = (FarmaciaJWTAuthentication,)
    permission_classes = (IsAuthenticated, CanViewOrderHistory)

    def get(self, request):
        orders = Order.objects.filter(user=request.user).prefetch_related(
            Prefetch('items', queryset=OrderItem.objects.order_by('id')),
        )
        return Response(OrderSerializer(orders, many=True).data)


class UserViewSet(viewsets.ModelViewSet):
    serializer_class = UserSerializer
    authentication_classes = (FarmaciaJWTAuthentication,)
    permission_classes = (IsAuthenticated, IsAdminOrModerator)
    pagination_class = StablePagination
    http_method_names = ('get', 'patch', 'head', 'options')

    def get_queryset(self):
        queryset = FarmaciaUser.objects.all().order_by('id')
        if self.action == 'list' and self.request.user.role == ROLE_MODERATOR:
            queryset = queryset.exclude(role=ROLE_ADMIN)
        return queryset

    def get_object(self):
        from django.shortcuts import get_object_or_404
        target = get_object_or_404(FarmaciaUser, pk=self.kwargs['pk'])
        if (
            self.request.user.role == ROLE_MODERATOR
            and target.role == ROLE_ADMIN
            and self.action != 'partial_update'
        ):
            raise PermissionDenied({'detail': 'Un moderador no puede recibir datos de administradores.'})
        return target

    def get_serializer_class(self):
        if self.action == 'partial_update':
            return UserUpdateSerializer
        return UserSerializer

    def partial_update(self, request, *args, **kwargs):
        target = self.get_object()
        actor = request.user

        if actor.role == ROLE_MODERATOR:
            if target.role == ROLE_ADMIN:
                raise PermissionDenied({'detail': 'Un moderador no puede editar administradores.'})
            if 'role' in request.data and request.data['role'] == ROLE_ADMIN:
                raise PermissionDenied({'detail': 'Un moderador no puede asignar el rol admin.'})

        serializer = self.get_serializer(target, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response(UserSerializer(updated).data)


class UserPermissionsView(APIView):
    authentication_classes = (FarmaciaJWTAuthentication,)
    permission_classes = (IsAuthenticated, IsAdmin)

    def get_object(self, user_id):
        try:
            return FarmaciaUser.objects.get(pk=user_id)
        except FarmaciaUser.DoesNotExist:
            from django.shortcuts import get_object_or_404
            get_object_or_404(FarmaciaUser, pk=user_id)

    def get(self, request, id):
        user = self.get_object(id)
        return Response({'permissions': user.permissions})

    def patch(self, request, id):
        user = self.get_object(id)
        serializer = PermissionsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user.permissions = serializer.validated_data['permissions']
        user.save(update_fields=('permissions',))
        return Response({'permissions': user.permissions})
