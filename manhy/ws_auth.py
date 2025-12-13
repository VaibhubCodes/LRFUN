from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.db import close_old_connections


@database_sync_to_async
def get_user_from_token(token: str):
    try:
        # 🔥 LAZY IMPORTS ONLY
        from django.contrib.auth.models import AnonymousUser

        jwt_auth = JWTAuthentication()
        validated = jwt_auth.get_validated_token(token)
        return jwt_auth.get_user(validated)
    except Exception:
        from django.contrib.auth.models import AnonymousUser
        return AnonymousUser()


class JwtAuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        close_old_connections()

        # 🔥 LAZY IMPORT
        from django.contrib.auth.models import AnonymousUser

        qs = parse_qs(scope.get("query_string", b"").decode())
        token = (qs.get("token", [None])[0] or "").strip()

        if token:
            scope["user"] = await get_user_from_token(token)
        else:
            scope["user"] = AnonymousUser()

        return await self.app(scope, receive, send)


def JwtAuthMiddlewareStack(inner):
    return JwtAuthMiddleware(inner)
