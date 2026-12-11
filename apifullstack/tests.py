from decimal import Decimal

from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    DEFAULT_PERMISSIONS,
    ROLE_ADMIN,
    ROLE_MODERATOR,
    ROLE_USER,
    FarmaciaUser,
    Product,
)


@override_settings(ROOT_URLCONF='apifullstack.urls')
class FarmaciaApiTests(APITestCase):
    def setUp(self):
        cache.clear()

    def auth_headers(self, user):
        from rest_framework_simplejwt.tokens import RefreshToken
        return {'HTTP_AUTHORIZATION': f'Bearer {RefreshToken.for_user(user).access_token}'}

    def create_user(self, email, role=ROLE_USER, active=True):
        return FarmaciaUser.objects.create_user(
            email=email,
            password='Segura-123!',
            run=f'19011022{email.count("a")}',  # unique per test where needed
            first_name='Persona',
            last_name='Prueba',
            role=role,
            is_active=active,
            permissions=DEFAULT_PERMISSIONS.copy(),
        )

    def test_register_login_refresh_and_inactive_rejection(self):
        register = self.client.post('/auth/register/', {
            'email': 'persona@gmail.com',
            'run': '19011022K',
            'password': 'Segura-123!',
            'first_name': 'Nombre',
            'last_name': 'Apellido',
            'region': 'Región Metropolitana',
            'commune': 'Santiago',
            'address': 'Dirección 123',
            'role': ROLE_ADMIN,
            'is_active': False,
        }, format='json')
        self.assertEqual(register.status_code, status.HTTP_201_CREATED)
        self.assertEqual(register.data['role'], ROLE_USER)
        self.assertTrue(register.data['is_active'])
        self.assertNotIn('password', register.data)
        registered_user = FarmaciaUser.objects.get(email='persona@gmail.com')
        self.assertTrue(registered_user.permissions['ver-historial'])

        login = self.client.post('/auth/login/', {
            'email': 'persona@gmail.com',
            'password': 'Segura-123!',
        }, format='json')
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn('access', login.data)
        self.assertIn('refresh', login.data)

        refresh = self.client.post('/auth/refresh/', {
            'refresh': login.data['refresh'],
        }, format='json')
        self.assertEqual(refresh.status_code, status.HTTP_200_OK)
        self.assertIn('access', refresh.data)

        invalid_refresh = self.client.post('/auth/refresh/', {
            'refresh': 'not-a-refresh-token',
        }, format='json')
        self.assertEqual(invalid_refresh.status_code, status.HTTP_401_UNAUTHORIZED)

        user = FarmaciaUser.objects.get(email='persona@gmail.com')
        user.is_active = False
        user.save(update_fields=('is_active',))
        inactive = self.client.post('/auth/login/', {
            'email': 'persona@gmail.com',
            'password': 'Segura-123!',
        }, format='json')
        self.assertEqual(inactive.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_registration_rejects_email_domains_not_allowed_by_the_frontend(self):
        response = self.client.post('/auth/register/', {
            'email': 'persona@example.com',
            'run': '19011022K',
            'password': 'Segura-123!',
            'first_name': 'Nombre',
            'last_name': 'Apellido',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)

    def test_product_public_read_and_admin_moderator_crud(self):
        public = self.client.get('/products/')
        self.assertEqual(public.status_code, status.HTTP_200_OK)

        moderator = self.create_user('moderador@ejemplo.cl', ROLE_MODERATOR)
        headers = self.auth_headers(moderator)
        created = self.client.post('/products/', {
            'name': 'Paracetamol',
            'price': '2490',
            'image': '/media/paracetamol.png',
            'category': 'Analgesicos',
            'is_offer': True,
        }, format='json', **headers)
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)

        patched = self.client.patch(f"/products/{created.data['id']}/", {
            'price': '2990',
        }, format='json', **headers)
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(str(patched.data['price']), '2990.00')

        deleted = self.client.delete(
            f"/products/{created.data['id']}/",
            **headers,
        )
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)

    def test_moderator_cannot_edit_admin_or_assign_admin(self):
        moderator = self.create_user('moderador@ejemplo.cl', ROLE_MODERATOR)
        admin = self.create_user('admin@ejemplo.cl', ROLE_ADMIN)
        headers = self.auth_headers(moderator)

        listed = self.client.get('/users/', **headers)
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        ids = [item['id'] for item in listed.data['results']]
        self.assertNotIn(admin.id, ids)

        blocked = self.client.patch(f'/users/{admin.id}/', {
            'is_active': False,
        }, format='json', **headers)
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)

        user = self.create_user('usuario@ejemplo.cl', ROLE_USER)
        promoted = self.client.patch(f'/users/{user.id}/', {
            'role': ROLE_ADMIN,
        }, format='json', **headers)
        self.assertEqual(promoted.status_code, status.HTTP_403_FORBIDDEN)

    def test_only_admin_can_manage_permissions(self):
        moderator = self.create_user('moderador@ejemplo.cl', ROLE_MODERATOR)
        admin = self.create_user('admin@ejemplo.cl', ROLE_ADMIN)
        user = self.create_user('usuario@ejemplo.cl', ROLE_USER)

        mod_headers = self.auth_headers(moderator)
        denied = self.client.get(
            f'/users/{user.id}/permissions/',
            **mod_headers,
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        admin_headers = self.auth_headers(admin)
        got = self.client.get(
            f'/users/{user.id}/permissions/',
            **admin_headers,
        )
        self.assertEqual(got.status_code, status.HTTP_200_OK)
        self.assertEqual(got.data['permissions'], DEFAULT_PERMISSIONS)

        patched = self.client.patch(
            f'/users/{user.id}/permissions/',
            {'permissions': {'comprar': False}},
            format='json',
            **admin_headers,
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertFalse(patched.data['permissions']['comprar'])
        self.assertTrue(patched.data['permissions']['ver-productos'])

    def test_model_and_product_validation(self):
        duplicate = FarmaciaUser.objects.create_user(
            email='usuario@ejemplo.cl',
            password='Segura-123!',
            run='19011022K',
            first_name='Uno',
            last_name='Dos',
        )
        self.assertTrue(duplicate.is_active)
        self.assertTrue(duplicate.permissions['ver-historial'])
        conflict = self.client.post('/auth/register/', {
            'email': 'usuario@ejemplo.cl',
            'run': '19011022K',
            'password': 'Segura-123!',
            'first_name': 'Dos',
            'last_name': 'Tres',
        }, format='json')
        self.assertEqual(conflict.status_code, status.HTTP_400_BAD_REQUEST)

        invalid = self.client.post('/products/', {
            'name': '',
            'price': '-1',
            'image': '',
            'category': '',
            'is_offer': False,
        }, format='json')
        self.assertEqual(invalid.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cart_checkout_preserves_order_prices_and_clears_cart(self):
        user = self.create_user('cliente@ejemplo.cl')
        product = Product.objects.create(
            name='Producto de prueba',
            price='12.50',
            image='/media/producto.png',
            category='Prueba',
        )
        headers = self.auth_headers(user)

        added = self.client.post(
            '/cart/items/',
            {'product_id': product.id, 'quantity': 2},
            format='json',
            **headers,
        )
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        incremented = self.client.post(
            '/cart/items/',
            {'product_id': product.id, 'quantity': 1},
            format='json',
            **headers,
        )
        self.assertEqual(incremented.status_code, status.HTTP_200_OK)
        self.assertEqual(incremented.data['quantity'], 3)

        cart = self.client.get('/cart/', **headers)
        self.assertEqual(cart.status_code, status.HTTP_200_OK)
        self.assertEqual(cart.data['total'], Decimal('37.50'))

        updated = self.client.patch(
            f"/cart/items/{added.data['id']}/",
            {'quantity': 2},
            format='json',
            **headers,
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)

        checkout = self.client.post('/cart/checkout/', {}, format='json', **headers)
        self.assertEqual(checkout.status_code, status.HTTP_201_CREATED)
        self.assertEqual(checkout.data['total'], '25.00')
        self.assertEqual(checkout.data['items'][0]['unit_price'], '12.50')
        self.assertEqual(checkout.data['items'][0]['quantity'], 2)

        product.price = '15.00'
        product.save(update_fields=('price',))
        history = self.client.get('/orders/', **headers)
        self.assertEqual(history.status_code, status.HTTP_200_OK)
        self.assertEqual(history.data[0]['items'][0]['unit_price'], '12.50')
        user.permissions['ver-historial'] = False
        user.save(update_fields=('permissions',))
        history_denied = self.client.get('/orders/', **headers)
        self.assertEqual(history_denied.status_code, status.HTTP_403_FORBIDDEN)
        user.permissions['ver-historial'] = True
        user.save(update_fields=('permissions',))

        history = self.client.get('/orders/', **headers)
        self.assertEqual(history.status_code, status.HTTP_200_OK)
        self.assertEqual(history.data[0]['items'][0]['unit_price'], '12.50')
        empty_cart = self.client.get('/cart/', **headers)
        self.assertEqual(empty_cart.data['items'], [])
        self.assertEqual(empty_cart.data['total'], Decimal('0.00'))

        empty_checkout = self.client.post(
            '/cart/checkout/',
            {},
            format='json',
            **headers,
        )
        self.assertEqual(empty_checkout.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cart_rejects_invalid_quantity_and_users_cannot_use_another_cart(self):
        user = self.create_user('cliente@ejemplo.cl')
        other_user = self.create_user('otra@ejemplo.cl')
        product = Product.objects.create(
            name='Producto de prueba',
            price='12.50',
            image='/media/producto.png',
            category='Prueba',
        )
        headers = self.auth_headers(user)
        invalid_quantity = self.client.post(
            '/cart/items/',
            {'product_id': product.id, 'quantity': 0},
            format='json',
            **headers,
        )
        self.assertEqual(invalid_quantity.status_code, status.HTTP_400_BAD_REQUEST)

        added = self.client.post(
            '/cart/items/',
            {'product_id': product.id},
            format='json',
            **headers,
        )
        other_headers = self.auth_headers(other_user)
        forbidden = self.client.delete(
            f"/cart/items/{added.data['id']}/",
            **other_headers,
        )
        self.assertEqual(forbidden.status_code, status.HTTP_404_NOT_FOUND)

        user.permissions['comprar'] = False
        user.save(update_fields=('permissions',))
        denied = self.client.post(
            '/cart/checkout/',
            {},
            format='json',
            **headers,
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

    def test_cart_mutations_require_purchase_permission(self):
        user = self.create_user('cliente@ejemplo.cl')
        product = Product.objects.create(
            name='Producto de prueba',
            price='12.50',
            image='/media/producto.png',
            category='Prueba',
        )
        headers = self.auth_headers(user)
        added = self.client.post(
            '/cart/items/',
            {'product_id': product.id},
            format='json',
            **headers,
        )
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        user.permissions['comprar'] = False
        user.save(update_fields=('permissions',))

        item_delete = self.client.delete(
            f"/cart/items/{added.data['id']}/",
            **headers,
        )
        cart_clear = self.client.delete('/cart/', **headers)

        self.assertEqual(item_delete.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(cart_clear.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(user.cart_items.count(), 1)
