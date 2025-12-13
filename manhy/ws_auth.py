from urllib.parse import parse_qs
from channels.db import database_sync_to_async
from django.db import close_old_connections
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import AccessToken
import logging

logger = logging.getLogger("django")


@database_sync_to_async
def get_user_from_token(token):
    try:
        from django.contrib.auth import get_user_model

        User = get_user_model()
        access = AccessToken(token)  # validates signature + expiry
        user_id = access.get("user_id")

        return User.objects.get(id=user_id)
    except Exception as e:
        logger.warning(f"WS token auth failed: {e}")
        return AnonymousUser()


class JwtAuthMiddleware:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        close_old_connections()

        # ✅ ALWAYS set a default user
        scope["user"] = AnonymousUser()

        qs = parse_qs(scope.get("query_string", b"").decode())
        token = qs.get("token", [None])[0]

        if token:
            scope["user"] = await get_user_from_token(token)

        logger.info(
            f"WS auth user={scope['user']} anon={scope['user'].is_anonymous}"
        )

        return await self.inner(scope, receive, send)


def JwtAuthMiddlewareStack(inner):
    return JwtAuthMiddleware(inner)
