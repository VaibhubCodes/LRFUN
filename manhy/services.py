import logging
from django.db import transaction
from django.utils import timezone
from .models import Room, Player, Question, AskedQuestion

logger = logging.getLogger(__name__)

# ------------------------
# HELPER
# ------------------------
def get_partner(room: Room, player: Player) -> Player:
    partner = room.players.exclude(id=player.id).first()
    if not partner:
        logger.warning(f"No partner found for player {player}")
    return partner

def ensure_room_ready(room: Room):
    if room.players.count() != 2:
        raise ValueError("Room needs exactly 2 players to start.")

# ------------------------
# ROOM START
# ------------------------
@transaction.atomic
def toss_and_start(room: Room):
    ensure_room_ready(room)
    if room.status != "WAITING":
        return room

    players = list(room.players.all())
    starter = players[0] if players[0].id % 2 == 0 else players[1]  # stable pseudo-random
    room.current_asker = starter
    room.status = "ACTIVE"
    room.save(update_fields=["current_asker", "status"])
    logger.info(f"Room {room.code} started. Starter: {starter.user.display_name}")
    return room

# ------------------------
# FETCH NEXT CARDS
# ------------------------
def next_cards_for_player(room: Room, player: Player, limit: int = 10):
    partner = get_partner(room, player)
    if not partner:
        return Question.objects.none()

    asked_ids = AskedQuestion.objects.filter(
        room=room,
        asker=player
    ).values_list("question_id", flat=True)

    # ✅ Player can ask questions of their own gender
    qs = (
        Question.objects.filter(
            is_active=True,
            for_gender=player.gender
        )
        .exclude(id__in=asked_ids)
        .order_by("?")[:limit]
    )

    logger.info(f"Next cards for {player.user.display_name} ({player.gender}): {qs.count()} questions")
    return qs

@transaction.atomic
def choose_question(room: Room, asker: Player, question: Question):
    """
    Choose a question for the current player to ask their partner.
    """
    if room.status != "ACTIVE":
        raise ValueError("Room not active.")
    if room.pending_id:
        raise ValueError("Pending question must be answered first.")
    if room.current_asker_id != asker.id:
        raise ValueError("Not your turn to ask.")
    if asker.ask_count >= room.question_cap:
        raise ValueError("Your question cap is finished.")

    # ✅ Get partner first
    partner = get_partner(room, asker)
    if not partner:
        raise ValueError("Partner not found.")

    # ✅ Validate question for this partner
    if question.for_gender != partner.gender or not question.is_active:
        raise ValueError("Invalid question for this player.")

    # Check if question was already asked
    already = AskedQuestion.objects.filter(room=room, asker=asker, question=question).exists()
    if already:
        raise ValueError("Question already asked (right swipe never repeats).")

    # Create the AskedQuestion
    order = AskedQuestion.objects.filter(room=room).count() + 1
    aq = AskedQuestion.objects.create(
        room=room,
        order=order,
        asker=asker,
        responder=partner,
        question=question,
        asked_at=timezone.now(),
    )

    # Update ask count
    asker.ask_count += 1
    asker.save(update_fields=["ask_count"])

    # Set as pending in room
    room.pending = aq
    room.save(update_fields=["pending"])
    return aq

# ------------------------
# ANSWER PENDING
# ------------------------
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
    logger.info(f"{responder.user.display_name} answered question #{aq.id}: {answer}")

    # Swap turn to responder (they now ask)
    room.pending = None
    room.current_asker = responder
    room.save(update_fields=["pending", "current_asker"])
    logger.info(f"Next asker is now {responder.user.display_name}")

    # Check if room finished
    players = list(room.players.all())
    if all(p.ask_count >= room.question_cap for p in players):
        room.status = "FINISHED"
        room.save(update_fields=["status"])
        logger.info(f"Room {room.code} finished!")

    return aq
