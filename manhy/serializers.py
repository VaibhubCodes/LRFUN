# =========================
# ✅ UPDATED
# manhy/serializers.py
# =========================
from rest_framework import serializers
from accounts.serializers import MeSerializer
from .models import Room, Player, Question, AskedQuestion


class PlayerSerializer(serializers.ModelSerializer):
    user = MeSerializer(read_only=True)

    class Meta:
        model = Player
        fields = ["id", "gender", "ask_count", "user"]


class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ["id", "text", "for_gender"]


class AskedQuestionSerializer(serializers.ModelSerializer):
    asker = PlayerSerializer(read_only=True)
    responder = PlayerSerializer(read_only=True)
    question = QuestionSerializer(read_only=True)

    class Meta:
        model = AskedQuestion
        fields = ["id", "order", "asked_at", "answered_at", "answer", "asker", "responder", "question"]


class RoomSerializer(serializers.ModelSerializer):
    players = PlayerSerializer(many=True, read_only=True)

    current_asker_id = serializers.IntegerField(source="current_asker.id", read_only=True, allow_null=True)
    pending_id = serializers.IntegerField(source="pending.id", read_only=True, allow_null=True)

    # ✅ IMPORTANT: nested objects for API-only UI
    current_asker = PlayerSerializer(read_only=True)
    pending = AskedQuestionSerializer(read_only=True)

    class Meta:
        model = Room
        fields = [
            "id",
            "code",
            "question_cap",
            "status",
            "players",
            "current_asker_id",
            "pending_id",
            "current_asker",
            "pending",
        ]


# ✅ State serializer includes pending question details (so frontend can be API-only)
class RoomStateSerializer(RoomSerializer):
    pending = AskedQuestionSerializer(read_only=True)
    current_asker = PlayerSerializer(read_only=True)

    class Meta(RoomSerializer.Meta):
        fields = RoomSerializer.Meta.fields + ["current_asker", "pending"]
