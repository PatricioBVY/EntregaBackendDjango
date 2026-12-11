from pathlib import Path
from uuid import uuid4

from django.contrib.auth.password_validation import validate_password
from django.core.files.storage import default_storage
from rest_framework import serializers

from .models import (
    HistoriaExito,
    Producto,
    Programa,
    RegistroInteres,
    UserRole,
    Usuario,
)


class ProductoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Producto
        fields = '__all__'


class ProgramaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Programa
        fields = '__all__'


class HistoriaExitoSerializer(serializers.ModelSerializer):
    class Meta:
        model = HistoriaExito
        fields = '__all__'


class RegistroInteresSerializer(serializers.ModelSerializer):
    class Meta:
        model = RegistroInteres
        fields = '__all__'
        read_only_fields = ('fecha_creacion',)

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get('request')
        if (
            request is None
            or request.method == 'POST'
            or not request.user.is_staff
        ):
            fields['contactado'].read_only = True
        return fields


class UsuarioRegistroSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = Usuario
        fields = ('username', 'email', 'password', 'first_name', 'last_name')

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        return Usuario.objects.create_user(
            **validated_data,
            rol=UserRole.DONOR,
        )


class UsuarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Usuario
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 'rol', 'foto_perfil_url')
        read_only_fields = fields


class UsuarioPerfilSerializer(serializers.ModelSerializer):
    foto_perfil = serializers.FileField(
        write_only=True,
        required=True,
        allow_empty_file=False,
    )

    class Meta:
        model = Usuario
        fields = (
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'rol',
            'foto_perfil_url',
            'foto_perfil',
        )
        read_only_fields = (
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'rol',
            'foto_perfil_url',
        )

    def validate_foto_perfil(self, uploaded_file):
        if uploaded_file.size > 10 * 1024 * 1024:
            raise serializers.ValidationError(
                'El archivo no puede superar los 10 MB.'
            )

        header = uploaded_file.read(12)
        uploaded_file.seek(0)
        formats = (
            (header.startswith(b'\x89PNG\r\n\x1a\n'), 'png'),
            (header.startswith(b'\xff\xd8\xff'), 'jpg'),
            (header.startswith((b'GIF87a', b'GIF89a')), 'gif'),
            (
                header.startswith(b'RIFF') and header[8:12] == b'WEBP',
                'webp',
            ),
        )
        extension = next(
            (extension for matches, extension in formats if matches),
            None,
        )
        if extension is None:
            raise serializers.ValidationError(
                'Formato no válido. Usa una imagen PNG, JPG, WEBP o GIF.'
            )

        uploaded_file.profile_extension = extension
        return uploaded_file

    def update(self, instance, validated_data):
        uploaded_file = validated_data['foto_perfil']
        extension = uploaded_file.profile_extension
        filename = f'profile_pictures/{instance.pk}/{uuid4().hex}.{extension}'
        stored_name = default_storage.save(filename, uploaded_file)
        request = self.context['request']
        instance.foto_perfil_url = request.build_absolute_uri(
            default_storage.url(stored_name)
        )
        instance.save(update_fields=('foto_perfil_url',))
        return instance
