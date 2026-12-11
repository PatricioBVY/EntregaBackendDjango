from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from rest_framework import serializers

from .models import (
    DEFAULT_PERMISSIONS,
    ROLE_CHOICES,
    ROLE_USER,
    CartItem,
    FarmaciaUser,
    Order,
    OrderItem,
    Product,
)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = FarmaciaUser
        fields = ('id', 'email', 'run', 'first_name', 'last_name', 'role', 'is_active')
        read_only_fields = ('id',)

    def validate_email(self, value):
        value = value.strip().lower()
        qs = FarmaciaUser.objects.filter(email__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('Ya existe un usuario con este email.')
        return value

    def validate_run(self, value):
        normalized = value.upper().replace('.', '').replace('-', '')
        if not (7 <= len(normalized) <= 9):
            raise serializers.ValidationError('El RUN tiene un formato inválido.')
        if not normalized[:-1].isdigit() or (
            not normalized[-1].isdigit() and normalized[-1] != 'K'
        ):
            raise serializers.ValidationError('El RUN tiene un formato inválido.')
        qs = FarmaciaUser.objects.filter(run__iexact=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('Ya existe un usuario con este RUN.')
        return normalized


class RegisterSerializer(UserSerializer):
    allowed_email_domains = {'duoc.cl', 'profesor.duoc.cl', 'gmail.com'}
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    region = serializers.CharField(required=False, allow_blank=True)
    commune = serializers.CharField(required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)

    class Meta(UserSerializer.Meta):
        fields = (
            'id', 'email', 'run', 'password', 'first_name', 'last_name',
            'region', 'commune', 'address', 'role', 'is_active',
        )
        read_only_fields = ('id', 'role', 'is_active')

    def validate_email(self, value):
        value = super().validate_email(value)
        if value.rsplit('@', 1)[-1] not in self.allowed_email_domains:
            raise serializers.ValidationError(
                'Solo se aceptan correos @duoc.cl, @profesor.duoc.cl y @gmail.com.'
            )
        return value

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages))
        return value

    def create(self, validated_data):
        return FarmaciaUser.objects.create_user(
            role=ROLE_USER,
            is_active=True,
            permissions=DEFAULT_PERMISSIONS.copy(),
            **validated_data,
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)


class ProductSerializer(serializers.ModelSerializer):
    price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)

    class Meta:
        model = Product
        fields = ('id', 'name', 'price', 'image', 'category', 'is_offer')
        read_only_fields = ('id',)

    def validate_name(self, value):
        if not value.strip():
            raise serializers.ValidationError('El nombre es obligatorio.')
        return value.strip()

    def validate_category(self, value):
        if not value.strip():
            raise serializers.ValidationError('La categoría es obligatoria.')
        return value.strip()

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError('El precio debe ser mayor que cero.')
        return value

    def validate_image(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('La imagen es obligatoria.')
        if value.startswith(('http://', 'https://')):
            URLValidator()(value)
        return value


class CartItemAddSerializer(serializers.Serializer):
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(),
        source='product',
    )
    quantity = serializers.IntegerField(
        min_value=1,
        max_value=2147483647,
        default=1,
    )


class CartItemUpdateSerializer(serializers.ModelSerializer):
    quantity = serializers.IntegerField(
        min_value=1,
        max_value=2147483647,
    )

    class Meta:
        model = CartItem
        fields = ('quantity',)


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = ('id', 'product', 'quantity', 'line_total')

    def get_line_total(self, obj):
        return obj.product.price * obj.quantity


class OrderItemSerializer(serializers.ModelSerializer):
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ('id', 'product', 'product_name', 'unit_price', 'quantity', 'line_total')

    def get_line_total(self, obj):
        return obj.unit_price * obj.quantity


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = ('id', 'status', 'total', 'created_at', 'items')


class UserUpdateSerializer(UserSerializer):
    role = serializers.ChoiceField(
        choices=[choice[0] for choice in ROLE_CHOICES],
        required=False,
    )
    is_active = serializers.BooleanField(required=False)


class PermissionsSerializer(serializers.Serializer):
    permissions = serializers.DictField(child=serializers.BooleanField())

    def validate_permissions(self, value):
        unknown = set(value) - set(DEFAULT_PERMISSIONS)
        if unknown:
            raise serializers.ValidationError({
                key: 'Permiso no reconocido.'
                for key in unknown
            })
        merged = DEFAULT_PERMISSIONS.copy()
        merged.update(value)
        return merged
