# =========================
# manhy/views.py
# =========================
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404

from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from .models import Room, Player, Question, AskedQuestion
from .serializers import (
    RoomSerializer,
    QuestionSerializer,
    AskedQuestionSerializer,
)
from .services import (
    toss_and_start,
    next_cards_for_player,
    choose_question,
    answer_pending,
)


# =========================
# WEBSOCKET BROADCAST (CANONICAL)
# =========================
def ws_broadcast(room_code: str, payload: dict):
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"room_{room_code}",
        {
            "type": "room_event",   # MUST MATCH consumer method
            "payload": payload,
        },
    )


# =========================
# ROOM CREATION
# =========================
class CreateRoomView(APIView):
    def post(self, request):
        cap = int(request.data.get("question_cap", 10))
        cap = max(1, min(cap, 100))

        room = Room.objects.create(
            created_by=request.user,
            question_cap=cap,
        )
        Player.objects.create(
            room=room,
            user=request.user,
            gender=request.user.gender,
        )

        return Response(RoomSerializer(room).data)


# =========================
# JOIN ROOM
# =========================
class JoinRoomView(APIView):
    def post(self, request, code):
        room = get_object_or_404(Room, code=code)

        if room.status != "WAITING":
            return Response(
                {"detail": "Room already started/finished."},
                status=400,
            )

        if room.players.count() >= 2:
            return Response({"detail": "Room is full."}, status=400)

        Player.objects.get_or_create(
            room=room,
            user=request.user,
            defaults={"gender": request.user.gender},
        )

        room = toss_and_start(room)

        ws_broadcast(
            room.code,
            {
                "type": "ROOM_STARTED",
                "room": RoomSerializer(room).data,
            },
        )

        return Response(RoomSerializer(room).data)


# =========================
# ROOM STATE
# =========================
class RoomStateView(APIView):
    def get(self, request, code):
        room = get_object_or_404(Room, code=code)
        return Response(RoomSerializer(room).data)


# =========================
# NEXT QUESTIONS (ASKER)
# =========================
class NextQuestionsView(APIView):
    def get(self, request, code):
        room = get_object_or_404(Room, code=code)
        player = get_object_or_404(Player, room=room, user=request.user)

        if room.status != "ACTIVE":
            return Response({"detail": "Room not active."}, status=400)

        if room.pending_id:
            return Response({"detail": "Pending question exists."}, status=400)

        if room.current_asker_id != player.id:
            return Response({"detail": "Not your ask turn."}, status=403)

        if player.ask_count >= room.question_cap:
            return Response([], status=200)

        cards = next_cards_for_player(
            room,
            player,
            limit=int(request.query_params.get("limit", 10)),
        )

        return Response(QuestionSerializer(cards, many=True).data)


# =========================
# CHOOSE QUESTION
# =========================
class ChooseQuestionView(APIView):
    def post(self, request, code):
        room = get_object_or_404(Room, code=code)
        asker = get_object_or_404(Player, room=room, user=request.user)

        question_id = request.data.get("question_id")
        question = get_object_or_404(Question, id=question_id)

        try:
            aq = choose_question(room, asker, question)
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)

        ws_broadcast(
            room.code,
            {
                "type": "QUESTION_FLASH",
                "asked": AskedQuestionSerializer(aq).data,
                "room": {
                    "code": room.code,
                    "pending_id": aq.id,
                },
            },
        )

        return Response(
            AskedQuestionSerializer(aq).data,
            status=status.HTTP_201_CREATED,
        )


# =========================
# ANSWER QUESTION
# =========================
class AnswerView(APIView):
    def post(self, request, code):
        room = get_object_or_404(Room, code=code)
        responder = get_object_or_404(Player, room=room, user=request.user)

        answer = request.data.get("answer")
        if answer not in {"MAYBE", "NO", "YES", "HELL_YES"}:
            return Response({"detail": "Invalid answer."}, status=400)

        try:
            aq = answer_pending(room, responder, answer)
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)

        room.refresh_from_db()

        ws_broadcast(
            room.code,
            {
                "type": "ANSWER_RECORDED",
                "asked": AskedQuestionSerializer(aq).data,
                "room": RoomSerializer(room).data,
            },
        )

        return Response(AskedQuestionSerializer(aq).data)


# =========================
# RESULTS
# =========================
class ResultsView(APIView):
    def get(self, request, code):
        room = get_object_or_404(Room, code=code)
        asked = AskedQuestion.objects.filter(room=room).order_by("order")

        return Response(
            {
                "room": RoomSerializer(room).data,
                "results": AskedQuestionSerializer(asked, many=True).data,
            }
        )
