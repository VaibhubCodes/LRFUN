# =========================
# ✅ UPDATED
# manhy/views.py
# =========================
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404

from .models import Room, Player, Question, AskedQuestion
from .serializers import RoomSerializer, RoomStateSerializer, QuestionSerializer, AskedQuestionSerializer
from .services import toss_and_start, next_cards_for_player, choose_question, answer_pending


class CreateRoomView(APIView):
    def post(self, request):
        cap = int(request.data.get("question_cap", 10))
        cap = max(1, min(cap, 100))

        room = Room.objects.create(created_by=request.user, question_cap=cap)
        Player.objects.create(room=room, user=request.user, gender=request.user.gender)

        room.refresh_from_db()
        return Response(RoomStateSerializer(room).data)


class JoinRoomView(APIView):
    def post(self, request, code):
        room = get_object_or_404(Room, code=code)
        if room.status != "WAITING":
            return Response({"detail": "Room already started/finished."}, status=400)

        if room.players.count() >= 2:
            return Response({"detail": "Room is full."}, status=400)

        Player.objects.get_or_create(room=room, user=request.user, defaults={"gender": request.user.gender})

        room = toss_and_start(room)
        room.refresh_from_db()
        return Response(RoomStateSerializer(room).data)


class RoomStateView(APIView):
    def get(self, request, code):
        room = get_object_or_404(Room, code=code)
        return Response(RoomStateSerializer(room).data)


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

        cards = next_cards_for_player(room, player, limit=int(request.query_params.get("limit", 10)))
        return Response(QuestionSerializer(cards, many=True).data)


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

        room.refresh_from_db()

        # ✅ Return room state in response for API-only clients
        return Response(
            {"asked": AskedQuestionSerializer(aq).data, "room": RoomStateSerializer(room).data},
            status=201,
        )


# =========================
# ✅ FIX: AnswerView returns NEXT CARDS for the responder (who becomes next asker)
# manhy/views.py
# =========================
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404

from .models import Room, Player, Question, AskedQuestion
from .serializers import RoomSerializer, RoomStateSerializer, QuestionSerializer, AskedQuestionSerializer
from .services import toss_and_start, next_cards_for_player, choose_question, answer_pending


class AnswerView(APIView):
    def post(self, request, code):
        room = get_object_or_404(Room, code=code)
        responder = get_object_or_404(Player, room=room, user=request.user)

        answer = request.data.get("answer")
        valid = {"MAYBE", "NO", "YES", "HELL_YES"}
        if answer not in valid:
            return Response({"detail": "Invalid answer."}, status=400)

        try:
            aq = answer_pending(room, responder, answer)
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)

        room.refresh_from_db()

        # ✅ After answering, responder becomes the next asker (if still ACTIVE)
        cards = []
        if (
            room.status == "ACTIVE"
            and room.pending_id is None
            and room.current_asker_id == responder.id
            and responder.ask_count < room.question_cap
        ):
            limit = int(request.query_params.get("limit", 12))
            qs = next_cards_for_player(room, responder, limit=limit)
            cards = QuestionSerializer(qs, many=True).data

        return Response(
            {
                "asked": AskedQuestionSerializer(aq).data,
                "room": RoomStateSerializer(room).data,
                "cards": cards,  # ✅ IMPORTANT
            }
        )


class ResultsView(APIView):
    def get(self, request, code):
        room = get_object_or_404(Room, code=code)
        asked = AskedQuestion.objects.filter(room=room).order_by("order")
        return Response(
            {"room": RoomSerializer(room).data, "results": AskedQuestionSerializer(asked, many=True).data}
        )
