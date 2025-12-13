from django.db import transaction
from django.utils import timezone
from .models import Room, Player, Question, AskedQuestion


# =========================
# HELPERS
# =========================
def get_partner(room: Room, player: Player) -> Player:
    return room.players.exclude(id=player.id).first()


def ensure_room_ready(room: Room):
    if room.players.count() != 2:
        raise ValueError("Room needs exactly 2 players to start.")


def get_max_questions(room: Room, asker: Player) -> int:
    """
    Max questions a player can ask =
    min(room.question_cap, total active questions for partner gender)
    """
    partner = get_partner(room, asker)
    if not partner:
        return 0

    total_available = Question.objects.filter(
        is_active=True,
        for_gender=partner.gender
    ).count()

    return min(room.question_cap, total_available)


# =========================
# GAME START
# =========================
@transaction.atomic
def toss_and_start(room: Room):
    ensure_room_ready(room)

    if room.status != "WAITING":
        return room

    players = list(room.players.all())
    starter = players[0] if players[0].id % 2 == 0 else players[1]

    room.current_asker = starter
    room.status = "ACTIVE"
    room.save(update_fields=["current_asker", "status"])

    return room


# =========================
# NEXT QUESTION CARDS
# =========================
def next_cards_for_player(room: Room, player: Player, limit: int = 10):
    partner = get_partner(room, player)
    if not partner:
        return Question.objects.none()

    asked_ids = AskedQuestion.objects.filter(
        room=room,
        asker=player
    ).values_list("question_id", flat=True)

    return (
        Question.objects.filter(
            is_active=True,
            for_gender=partner.gender
        )
        .exclude(id__in=asked_ids)
        .order_by("?")[:limit]
    )


# =========================
# CHOOSE QUESTION
# =========================
@transaction.atomic
def choose_question(room: Room, asker: Player, question: Question):
    if room.status != "ACTIVE":
        raise ValueError("Room not active.")
    if room.pending_id:
        raise ValueError("Pending question must be answered first.")
    if room.current_asker_id != asker.id:
        raise ValueError("Not your turn to ask.")

    partner = get_partner(room, asker)
    if not partner:
        raise ValueError("Partner not found.")

    max_questions = get_max_questions(room, asker)
    if asker.ask_count >= max_questions:
        raise ValueError("Your question limit is finished.")

    if not question.is_active or question.for_gender != partner.gender:
        raise ValueError("Invalid question for this player.")

    already = AskedQuestion.objects.filter(
        room=room,
        asker=asker,
        question=question
    ).exists()

    if already:
        raise ValueError("Question already asked.")

    order = AskedQuestion.objects.filter(room=room).count() + 1

    aq = AskedQuestion.objects.create(
        room=room,
        order=order,
        asker=asker,
        responder=partner,
        question=question,
        asked_at=timezone.now(),
    )

    asker.ask_count += 1
    asker.save(update_fields=["ask_count"])

    room.pending = aq
    room.save(update_fields=["pending"])

    return aq


# =========================
# ANSWER QUESTION
# =========================
@transaction.atomic
def answer_pending(room: Room, responder: Player, answer: str):
    if room.status != "ACTIVE":
        raise ValueError("Room not active.")
    if not room.pending:
        raise ValueError("No pending question.")

    aq = room.pending

    if aq.responder_id != responder.id:
        raise ValueError("Not your question to answer.")

    aq.answer = answer
    aq.answered_at = timezone.now()
    aq.save(update_fields=["answer", "answered_at"])

    room.pending = None
    room.current_asker = responder
    room.save(update_fields=["pending", "current_asker"])

    # =========================
    # FINISH CHECK (CORRECT)
    # =========================
    players = list(room.players.all())
    if all(
        p.ask_count >= get_max_questions(room, p)
        for p in players
    ):
        room.status = "FINISHED"
        room.save(update_fields=["status"])

    return aq
