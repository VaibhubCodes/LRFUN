from urllib.parse import parse_qs
from channels.db import database_sync_to_async
from django.db import close_old_connections
from rest_framework_simplejwt.tokens import AccessToken


@database_sync_to_async
def get_user_from_token(token):
    try:
        # 🔥 LAZY IMPORTS — ONLY HERE
        from django.contrib.auth import get_user_model

        User = get_user_model()
        access = AccessToken(token)
        return User.objects.get(id=access["user_id"])
    except Exception:
        return None


class JwtAuthMiddleware:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        close_old_connections()

        qs = parse_qs(scope.get("query_string", b"").decode())
        token = qs.get("token", [None])[0]

        scope["user"] = None

        if token:
            scope["user"] = await get_user_from_token(token)

        return await self.inner(scope, receive, send)


def JwtAuthMiddlewareStack(inner):
    return JwtAuthMiddleware(inner)
