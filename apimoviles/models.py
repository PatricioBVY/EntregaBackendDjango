from django.db import models
from django.contrib.auth.models import AbstractUser

# ==========================================
# 1. USUARIOS Y AUTENTICACIÓN
# ==========================================
class UserRole(models.TextChoices):
    GUEST = 'GUEST', 'Invitado'
    DONOR = 'DONOR', 'Donante / Empresa Colaboradora'
    ADMIN_TEAM = 'ADMIN_TEAM', 'Equipo de Vinculación (Admin)'

class Usuario(AbstractUser):
    rol = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.DONOR
    )
    foto_perfil_url = models.URLField(blank=True, null=True)

    def __str__(self):
        return f"{self.username} ({self.get_rol_display()})"


# ==========================================
# 2. SOLICITUDES DE REGISTRO / VOLUNTARIADO
# ==========================================
class TipoColaboracion(models.TextChoices):
    DONACION_TRATAMIENTO = 'DONACION_TRATAMIENTO', 'Donación para Tratamientos'
    DONACION_EQUIPAMIENTO = 'DONACION_EQUIPAMIENTO', 'Aporte de Equipamiento Médico'
    VOLUNTARIADO_SALUD = 'VOLUNTARIADO_SALUD', 'Voluntariado Médico / Salud'
    ALIANZA_EMPRESA_SALUD = 'ALIANZA_EMPRESA_SALUD', 'Alianza Corporativa de Salud RSE'

class RegistroInteres(models.Model):
    nombre_completo = models.CharField(max_length=150)
    email = models.EmailField()
    telefono = models.CharField(max_length=20, blank=True, null=True)
    organizacion = models.CharField(max_length=150, blank=True, null=True)
    tipo_colaboracion = models.CharField(
        max_length=30,
        choices=TipoColaboracion.choices,
        default=TipoColaboracion.DONACION_TRATAMIENTO
    )
    mensaje = models.TextField(blank=True, null=True)
    contactado = models.BooleanField(default=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nombre_completo} - {self.get_tipo_colaboracion_display()}"


# ==========================================
# 3. CATÁLOGO: CAUSAS Y EQUIPOS MÉDICOS
# ==========================================
class Producto(models.Model):
    nombre = models.CharField(max_length=150)
    precio = models.IntegerField()
    categoria = models.CharField(max_length=100)
    descripcion = models.TextField()
    nota_impacto = models.CharField(max_length=255)
    es_popular = models.BooleanField(default=False)
    imagen_url = models.URLField(blank=True, null=True)

    def __str__(self):
        return self.nombre


# ==========================================
# 4. PROGRAMAS MÉDICOS Y PREVENCIÓN
# ==========================================
class Programa(models.Model):
    titulo = models.CharField(max_length=150)
    categoria = models.CharField(max_length=100)
    descripcion = models.TextField()
    publico_objetivo = models.CharField(max_length=200)
    duracion = models.CharField(max_length=100)
    insignia = models.CharField(max_length=100)

    def __str__(self):
        return self.titulo


# ==========================================
# 5. HISTORIAS DE ÉXITO
# ==========================================
class HistoriaExito(models.Model):
    titulo = models.CharField(max_length=150)
    protagonista = models.CharField(max_length=150)
    cita = models.TextField()
    texto_historia = models.TextField()
    insignia_impacto = models.CharField(max_length=100)
    anio = models.CharField(max_length=4)

    def __str__(self):
        return self.titulo