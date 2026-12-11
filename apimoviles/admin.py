from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import HistoriaExito, Producto, Programa, RegistroInteres, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Perfil', {'fields': ('rol', 'foto_perfil_url')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Perfil', {'fields': ('rol', 'foto_perfil_url')}),
    )
    list_display = ('username', 'email', 'rol', 'is_staff', 'is_active')
    list_filter = ('rol', 'is_staff', 'is_active')


admin.site.register((Producto, Programa, HistoriaExito, RegistroInteres))
