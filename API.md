# API REST

La API usa JSON y está disponible bajo `/api/v1/`. En la red local, la base URL
es `http://192.168.1.94:12696/api/v1/`. El equipo cliente debe estar en la misma
red y el puerto 12696 debe estar permitido por el firewall.

Las respuestas GET de productos, programas e historias de éxito se cachean
durante 5 minutos por defecto. El caché es local al proceso de Django y se
invalida cuando cualquiera de esos modelos se guarda o elimina. Puedes ajustar
la duración en segundos con la variable de entorno `CATALOG_CACHE_TTL`. Las
solicitudes de interés, autenticación y perfil no se cachean.

## Preparación

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:12696
```

La cuenta creada con `createsuperuser` permite administrar los catálogos desde
`/admin/` y gestionar solicitudes de interés en la API.

El servidor escucha en todas las interfaces y acepta solicitudes dirigidas a
`192.168.1.94`. Si la dirección IP del equipo cambia, actualice `ALLOWED_HOSTS`
y la URL base configurada en la aplicación cliente. La lista predeterminada de
orígenes CORS permite `localhost` y `127.0.0.1` en los puertos 3000 y 5173. Para
otros clientes web, configure `CORS_ALLOWED_ORIGINS` con el origen del cliente
(no con la dirección de la API), como una lista separada por comas.

## Autenticación

`POST /auth/registro/` crea una cuenta de donante y devuelve un token:

```json
{
  "username": "donante",
  "email": "donante@example.com",
  "password": "una-clave-segura"
}
```

`POST /auth/token/` acepta `username` y `password` y devuelve un token para una
cuenta existente. En las peticiones autenticadas, envíe:

```http
Authorization: Token <token>
```

`GET /auth/yo/` devuelve el perfil de la cuenta autenticada. El rol no se puede
seleccionar en el registro público. Las operaciones administrativas de registros
de interés requieren un usuario marcado como `is_staff` en Django.

Para guardar o reemplazar la foto de perfil, envía `PATCH /auth/yo/` con
autenticación `Authorization: Token <token>` y cuerpo `multipart/form-data`.
El nombre del campo del archivo debe ser `foto_perfil`. Se aceptan PNG, JPG,
WEBP y GIF (incluidos GIF animados), hasta 10 MB. No establezcas manualmente el
encabezado `Content-Type` en clientes como `fetch`: deja que la plataforma
genere el boundary de multipart. La respuesta incluye `foto_perfil_url` con la
URL absoluta del archivo guardado bajo `MEDIA_ROOT`. En desarrollo, los
archivos se sirven desde `/media/`; en producción configura un servidor de
archivos/media persistente para servir `MEDIA_ROOT`.

Ejemplo con `curl`:

```powershell
curl.exe -X PATCH "http://192.168.1.94:12696/api/v1/auth/yo/" `
  -H "Authorization: Token TU_TOKEN" `
  -F "foto_perfil=@C:\ruta\a\avatar.gif"
```

## Recursos

| Ruta | Acceso |
|---|---|
| `/productos/`, `/productos/{id}/` | GET público |
| `/programas/`, `/programas/{id}/` | GET público |
| `/historias-exito/`, `/historias-exito/{id}/` | GET público |
| `/registros-interes/` | POST público; GET para staff |
| `/registros-interes/{id}/` | PATCH y DELETE para staff |

Los catálogos son de solo lectura por la API. El formulario público de interés
acepta `nombre_completo`, `email`, `telefono`, `organizacion`,
`tipo_colaboracion` y `mensaje`; el servidor guarda `contactado: false`.
Solo staff puede listar solicitudes, actualizar `contactado` (por ejemplo,
`{"contactado": true}`) o eliminar una solicitud. Los endpoints no admiten
`PUT`. Las respuestas y errores usan JSON.
