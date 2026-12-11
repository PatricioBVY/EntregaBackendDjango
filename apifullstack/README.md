# API de Farmacia de Raza

Esta implementación se encuentra dentro de `apifullstack/`. No modifica ni reemplaza
la API existente de `apimoviles`.

La aplicación ya está registrada en el proyecto, disponible bajo `/api/` y usa
JWT en sus endpoints autenticados. Para configurar CORS, define los orígenes del
cliente mediante una variable de entorno:

```text
CORS_ALLOWED_ORIGINS=http://localhost:5173
```

## Configuración segura

En desarrollo local, `DJANGO_DEBUG` es `true` por defecto y se usa una clave
marcada exclusivamente para desarrollo. En producción, configura una clave
única y larga en `DJANGO_SECRET_KEY` y establece `DJANGO_DEBUG=false`. La API
rechaza iniciar en producción si no se proporciona la clave. No publiques
secretos ni los guardes en el repositorio.

Configura también `ALLOWED_HOSTS` y `CORS_ALLOWED_ORIGINS` con los dominios
necesarios para cada entorno. No despliegues con `DEBUG=true` ni expongas el
servidor de desarrollo de Django a Internet.

## Dependencias

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
```

Para crear un administrador de esta API:

```python
python manage.py shell
from apifullstack.models import FarmaciaUser
FarmaciaUser.objects.create_superuser(
    email='admin@ejemplo.cl',
    password='UNA_CONTRASENA_SEGURA',
    run='11111111K',
    first_name='Admin',
    last_name='Farmacia',
)
```

Los endpoints expuestos son:

- `POST /api/auth/register/`
- `POST /api/auth/login/`
- `POST /api/auth/refresh/`
- `GET/POST /api/products/`
- `PATCH/DELETE /api/products/{id}/`
- `GET /api/cart/` (requiere `ver-carrito`)
- `DELETE /api/cart/` (requiere `comprar`)
- `POST /api/cart/items/` (agregar producto; si ya está, suma la cantidad)
- `PATCH/DELETE /api/cart/items/{id}/` (requiere `comprar`)
- `POST /api/cart/checkout/` (crear pedido pendiente y vaciar el carrito)
- `GET /api/orders/` (historial propio; requiere permiso `ver-historial`)
- `GET/PATCH /api/users/` y `/api/users/{id}/`
- `GET/PATCH /api/users/{id}/permissions/`

Las peticiones de carrito y compra requieren un token `Bearer` y respetan los
permisos `ver-carrito` y `comprar` del usuario. La confirmación guarda el nombre y
precio de cada producto al momento de la compra. Registra el pedido como
pendiente; este backend no procesa pagos ni administra inventario.

El permiso `ver-historial` está habilitado por defecto para usuarios nuevos. La
migración `0003_enable_order_history_for_existing_users` lo activa también para
las cuentas existentes, sin modificar sus otros permisos.

Para agregar un producto al carrito, envía `POST /api/cart/items/`:

```json
{
  "product_id": 1,
  "quantity": 2
}
```

Para completar la compra, envía `POST /api/cart/checkout/` con un carrito no
vacío. La respuesta incluye el pedido creado y sus líneas; el carrito se vacía
solo si el pedido se guarda correctamente.
