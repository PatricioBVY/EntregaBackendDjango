from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.contrib.auth.models import Group, Permission
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q


ROLE_USER = 'usuario'
ROLE_MODERATOR = 'moderador'
ROLE_ADMIN = 'admin'
ROLE_CHOICES = (
    (ROLE_USER, 'Usuario'),
    (ROLE_MODERATOR, 'Moderador'),
    (ROLE_ADMIN, 'Administrador'),
)

DEFAULT_PERMISSIONS = {
    'ver-productos': True,
    'comprar': True,
    'ver-carrito': True,
    'acceso-admin': False,
    'editar-perfil': True,
    'ver-historial': True,
}

RUN_VALIDATOR = RegexValidator(
    regex=r'^[0-9]{7,8}[0-9Kk]$',
    message='El RUN debe contener solo números y dígito verificador, por ejemplo 19011022K.',
)


class FarmaciaUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('El email es obligatorio.')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('role', ROLE_ADMIN)
        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if extra_fields.get('role') != ROLE_ADMIN:
            raise ValueError('Un superusuario debe tener rol admin.')
        return self.create_user(email, password, **extra_fields)


class FarmaciaUser(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    run = models.CharField(max_length=12, validators=[RUN_VALIDATOR])
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    region = models.CharField(max_length=150, blank=True)
    commune = models.CharField(max_length=150, blank=True)
    address = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_USER)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    permissions = models.JSONField(default=dict)
    groups = models.ManyToManyField(
        Group,
        blank=True,
        related_name='farmacia_users',
        related_query_name='farmacia_user',
    )
    user_permissions = models.ManyToManyField(
        Permission,
        blank=True,
        related_name='farmacia_users',
        related_query_name='farmacia_user',
    )

    objects = FarmaciaUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['run', 'first_name', 'last_name']

    def save(self, *args, **kwargs):
        if not isinstance(self.permissions, dict) or not self.permissions:
            self.permissions = DEFAULT_PERMISSIONS.copy()
        else:
            merged = DEFAULT_PERMISSIONS.copy()
            merged.update(self.permissions)
            self.permissions = merged
        super().save(*args, **kwargs)


class Product(models.Model):
    name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    image = models.CharField(max_length=500)
    category = models.CharField(max_length=150)
    is_offer = models.BooleanField(default=False)

    class Meta:
        ordering = ('id',)


class CartItem(models.Model):
    user = models.ForeignKey(
        FarmaciaUser,
        on_delete=models.CASCADE,
        related_name='cart_items',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='cart_items',
    )
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('user', 'product'),
                name='unique_cart_product_per_user',
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name='cart_item_quantity_positive',
            ),
        ]


class Order(models.Model):
    STATUS_PENDING = 'pendiente'
    STATUS_CHOICES = ((STATUS_PENDING, 'Pendiente'),)

    user = models.ForeignKey(
        FarmaciaUser,
        on_delete=models.PROTECT,
        related_name='orders',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    total = models.DecimalField(max_digits=30, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-id')


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        related_name='order_items',
        blank=True,
        null=True,
    )
    product_name = models.CharField(max_length=255)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name='order_item_quantity_positive',
            ),
        ]
