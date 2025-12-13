# manhy/ws_auth.py

from urllib.parse import parse_qs
from channels.middleware import BaseMiddleware
from channels.db import database_sync_to_async

class JWTAuthMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        # lazy import (CRITICAL)
        from django.contrib.auth.models import AnonymousUser

        scope["user"] = AnonymousUser()

        query_string = scope.get("query_string", b"").decode()
        query_params = parse_qs(query_string)

        token_list = query_params.get("token")
        if token_list:
            user = await self.get_user_from_token(token_list[0])
            if user:
                scope["user"] = user

        return await super().__call__(scope, receive, send)

    @database_sync_to_async
    def get_user_from_token(self, token):
        # lazy imports (CRITICAL)
        from rest_framework_simplejwt.authentication import JWTAuthentication
        from django.contrib.auth import get_user_model

        try:
            validated = JWTAuthentication().get_validated_token(token)
            user = JWTAuthentication().get_user(validated)
            return user
        except Exception:
            return None
