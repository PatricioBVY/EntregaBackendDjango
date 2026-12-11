from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import AccessToken

from .models import FarmaciaUser


class FarmaciaJWTAuthentication(BaseAuthentication):
    keyword = 'Bearer'

    def authenticate_header(self, request):
        return self.keyword

    def authenticate(self, request):
        header = request.headers.get('Authorization')
        if not header:
            return None
        parts = header.split()
        if len(parts) != 2 or parts[0].lower() != self.keyword.lower():
            return None
        try:
            token = AccessToken(parts[1])
            user = FarmaciaUser.objects.get(pk=token['user_id'])
        except (KeyError, FarmaciaUser.DoesNotExist, InvalidToken, TokenError):
            raise AuthenticationFailed({'detail': 'Credenciales inválidas o sesión expirada.'})
        if not user.is_active:
            raise AuthenticationFailed({'detail': 'La cuenta está inactiva.'})
        return (user, token)
