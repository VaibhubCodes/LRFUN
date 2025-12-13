import os

# 🔴 MUST BE FIRST
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "couplegame.settings")

from django.core.asgi import get_asgi_application

# ✅ Initialize Django FIRST
django_asgi_app = get_asgi_application()

# 🔥 ONLY AFTER THIS — import Channels & app code
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator

from manhy.routing import websocket_urlpatterns
from manhy.ws_auth import JwtAuthMiddlewareStack

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": AllowedHostsOriginValidator(
            JwtAuthMiddlewareStack(
                URLRouter(websocket_urlpatterns)
            )
        ),
    }
)
