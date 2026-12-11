from urllib.parse import urlparse

from django.core.cache import caches
from django.urls import reverse
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase

from .models import HistoriaExito, Producto, Programa, RegistroInteres, UserRole, Usuario


class ApiTests(APITestCase):
    def setUp(self):
        caches['catalog'].clear()
        self.productos_url = reverse('producto-list')

    def test_catalog_is_public_read_only_and_returns_expected_fields(self):
        Producto.objects.create(
            nombre='Kit de curaciones',
            precio=10000,
            categoria='Salud',
            descripcion='Kit básico',
            nota_impacto='Apoya tratamientos',
        )

        response = self.client.get(self.productos_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            set(response.data[0]),
            {
                'id', 'nombre', 'precio', 'categoria', 'descripcion',
                'nota_impacto', 'es_popular', 'imagen_url',
            },
        )

        response = self.client.post(
            self.productos_url,
            {
                'nombre': 'Termómetro',
                'precio': 5000,
                'categoria': 'Salud',
                'descripcion': 'Termómetro digital',
                'nota_impacto': 'Apoya tratamientos',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        self.client.force_authenticate(
            user=Usuario.objects.create_user(
                username='equipo-catalogo',
                password='Seguro-xX91!!',
                is_staff=True,
            )
        )
        response = self.client.delete(
            reverse('producto-detail', args=(Producto.objects.first().pk,))
        )
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_catalog_responses_are_cached_and_invalidated_after_model_save(self):
        product = Producto.objects.create(
            nombre='Producto original',
            precio=10000,
            categoria='Salud',
            descripcion='Descripción',
            nota_impacto='Impacto',
        )

        first_response = self.client.get(self.productos_url)
        self.assertEqual(first_response.data[0]['nombre'], 'Producto original')
        self.assertIn('max-age=300', first_response['Cache-Control'])

        product.nombre = 'Producto actualizado'
        with self.captureOnCommitCallbacks(execute=True):
            product.save(update_fields=('nombre',))

        second_response = self.client.get(self.productos_url)
        self.assertEqual(second_response.data[0]['nombre'], 'Producto actualizado')

    def test_program_and_success_story_catalogs_are_public_read_only(self):
        programa = Programa.objects.create(
            titulo='Prevención',
            categoria='Salud',
            descripcion='Programa preventivo',
            publico_objetivo='Comunidad',
            duracion='6 semanas',
            insignia='Prevención',
        )
        historia = HistoriaExito.objects.create(
            titulo='Historia',
            protagonista='Paciente',
            cita='Gracias',
            texto_historia='Testimonio',
            insignia_impacto='Esperanza',
            anio='2026',
        )

        for route_name, instance, expected_fields in (
            (
                'programa-detail',
                programa,
                {
                    'id', 'titulo', 'categoria', 'descripcion',
                    'publico_objetivo', 'duracion', 'insignia',
                },
            ),
            (
                'historia-exito-detail',
                historia,
                {
                    'id', 'titulo', 'protagonista', 'cita',
                    'texto_historia', 'insignia_impacto', 'anio',
                },
            ),
        ):
            response = self.client.get(reverse(route_name, args=(instance.pk,)))
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(set(response.data), expected_fields)

            response = self.client.patch(
                reverse(route_name, args=(instance.pk,)),
                {},
                format='json',
            )
            self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_registration_creates_donor_and_returns_token(self):
        response = self.client.post(
            reverse('registro-usuario'),
            {
                'username': 'donante',
                'email': 'donante@example.com',
                'password': 'Seguro-xX91!!',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['usuario']['rol'], UserRole.DONOR)
        self.assertTrue(response.data['token'])
        user = Usuario.objects.get(username='donante')
        self.assertTrue(user.check_password('Seguro-xX91!!'))
        self.assertNotIn('password', response.data['usuario'])

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        profile_response = self.client.get(reverse('usuario-actual'))
        self.assertEqual(profile_response.status_code, status.HTTP_200_OK)
        self.assertEqual(profile_response.data['username'], 'donante')

    def test_authenticated_user_can_upload_and_retrieve_a_gif_profile_picture(self):
        user = Usuario.objects.create_user(
            username='usuario-gif',
            password='Seguro-xX91!!',
        )
        self.client.force_authenticate(user=user)
        gif_content = (
            b'GIF89a\x01\x00\x01\x00\x80\x00\x00'
            b'\x00\x00\x00\xff\xff\xff!\xf9\x04\x00\x00\x00\x00\x00'
            b',\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;'
        )
        upload = SimpleUploadedFile(
            'avatar.gif',
            gif_content,
            content_type='image/gif',
        )

        response = self.client.patch(
            reverse('usuario-actual'),
            {'foto_perfil': upload},
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['foto_perfil_url'].endswith('.gif'))
        stored_name = urlparse(response.data['foto_perfil_url']).path.split(
            '/media/',
            1,
        )[1]
        try:
            self.assertTrue(default_storage.exists(stored_name))
            with default_storage.open(stored_name, 'rb') as stored_file:
                self.assertEqual(stored_file.read(), gif_content)

            profile_response = self.client.get(reverse('usuario-actual'))
            self.assertEqual(profile_response.status_code, status.HTTP_200_OK)
            self.assertEqual(
                profile_response.data['foto_perfil_url'],
                response.data['foto_perfil_url'],
            )
        finally:
            if default_storage.exists(stored_name):
                default_storage.delete(stored_name)

    def test_profile_picture_upload_rejects_non_image_files(self):
        user = Usuario.objects.create_user(
            username='usuario-archivo-invalido',
            password='Seguro-xX91!!',
        )
        self.client.force_authenticate(user=user)
        upload = SimpleUploadedFile(
            'avatar.gif',
            b'not actually an image',
            content_type='image/gif',
        )

        response = self.client.patch(
            reverse('usuario-actual'),
            {'foto_perfil': upload},
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('foto_perfil', response.data)

    def test_token_login_and_public_interest_submission(self):
        user = Usuario.objects.create_user(
            username='voluntario',
            password='Seguro-xX91!!',
        )
        token_response = self.client.post(
            reverse('obtener-token'),
            {'username': user.username, 'password': 'Seguro-xX91!!'},
            format='json',
        )
        self.assertEqual(token_response.status_code, status.HTTP_200_OK)
        self.assertTrue(token_response.data['token'])

        response = self.client.post(
            reverse('registro-interes-list'),
            {
                'nombre_completo': 'Persona interesada',
                'email': 'interes@example.com',
                'tipo_colaboracion': 'VOLUNTARIADO_SALUD',
                'mensaje': 'Quiero colaborar',
                'contactado': True,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        registro = RegistroInteres.objects.get(email='interes@example.com')
        self.assertFalse(registro.contactado)

        private_response = self.client.get(reverse('registro-interes-list'))
        self.assertIn(
            private_response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_staff_can_list_patch_and_delete_interest_records(self):
        staff = Usuario.objects.create_user(
            username='equipo',
            password='Seguro-xX91!!',
            is_staff=True,
        )
        self.client.force_authenticate(user=staff)
        registro = RegistroInteres.objects.create(
            nombre_completo='Persona interesada',
            email='interes@example.com',
        )
        response = self.client.get(reverse('registro-interes-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

        response = self.client.patch(
            reverse('registro-interes-detail', args=(registro.pk,)),
            {'contactado': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        registro.refresh_from_db()
        self.assertTrue(registro.contactado)

        response = self.client.put(
            reverse('registro-interes-detail', args=(registro.pk,)),
            {'contactado': False},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        response = self.client.delete(
            reverse('registro-interes-detail', args=(registro.pk,))
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(RegistroInteres.objects.filter(pk=registro.pk).exists())

    def test_authenticated_non_staff_cannot_read_or_manage_interest_records(self):
        donor = Usuario.objects.create_user(
            username='donante-intereses',
            password='Seguro-xX91!!',
        )
        self.client.force_authenticate(user=donor)

        response = self.client.get(reverse('registro-interes-list'))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        registro = RegistroInteres.objects.create(
            nombre_completo='Persona interesada',
            email='privado@example.com',
        )
        response = self.client.patch(
            reverse('registro-interes-detail', args=(registro.pk,)),
            {'contactado': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_configured_frontend_origin_receives_cors_header(self):
        response = self.client.get(
            self.productos_url,
            HTTP_ORIGIN='http://localhost:3000',
        )
        self.assertEqual(
            response['Access-Control-Allow-Origin'],
            'http://localhost:3000',
        )
