# =========================
# manhy/consumers.py
# =========================
import json
from channels.generic.websocket import AsyncWebsocketConsumer


class RoomConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.code = self.scope["url_route"]["kwargs"]["code"]
        self.group_name = f"room_{self.code}"

        user = self.scope.get("user")
        if not user or user.is_anonymous:
            await self.close(code=4401)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        await self.send(
            text_data=json.dumps(
                {
                    "type": "CONNECTED",
                    "room": self.code,
                }
            )
        )

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        # No client → server messages required
        pass

    # 🔒 MUST MATCH ws_broadcast type EXACTLY
    async def room_event(self, event):
        await self.send(text_data=json.dumps(event["payload"]))
