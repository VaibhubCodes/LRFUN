from django.urls import re_path
from .consumers import RoomConsumer

websocket_urlpatterns = [
    re_path(r"ws/manhy/(?P<code>[A-Z0-9]+)/$", RoomConsumer.as_asgi()),
]
