from django.db import transaction
from django.utils import timezone
from .models import Room, Player, Question, AskedQuestion


def get_partner(room: Room, player: Player) -> Player:
    return room.players.exclude(id=player.id).first()


def ensure_room_ready(room: Room):
    if room.players.count() != 2:
        raise ValueError("Room needs exactly 2 players to start.")


@transaction.atomic
def toss_and_start(room: Room):
    ensure_room_ready(room)

    if room.status != "WAITING":
        return room

    players = list(room.players.all())

    # stable pseudo-random toss
    starter = players[0] if players[0].id % 2 == 0 else players[1]

    room.current_asker = starter
    room.status = "ACTIVE"
    room.save(update_fields=["current_asker", "status"])

    return room


def next_cards_for_player(room: Room, player: Player, limit: int = 10):
    # room must be active
    if room.status != "ACTIVE":
        return Question.objects.none()

    partner = get_partner(room, player)
    if not partner:
        return Question.objects.none()

    # fetch already asked questions by this player
    asked_ids = AskedQuestion.objects.filter(
        room=room,
        asker=player
    ).values_list("question_id", flat=True)

    # fetch questions that match *partner.gender*
    qs = (
        Question.objects.filter(
            is_active=True,
            for_gender=partner.gender
        )
        .exclude(id__in=list(asked_ids))
        .order_by("?")[:limit]
    )

    return qs


@transaction.atomic
def choose_question(room: Room, asker: Player, question: Question):
    if room.status != "ACTIVE":
        raise ValueError("Room not active.")
    if room.pending_id:
        raise ValueError("Pending question must be answered first.")
    if room.current_asker_id != asker.id:
        raise ValueError("Not your turn to ask.")
    if asker.ask_count >= room.question_cap:
        raise ValueError("Your question cap is finished.")

    partner = get_partner(room, asker)
    if not partner:
        raise ValueError("Partner not found.")

    # gender validation
    if question.for_gender != partner.gender or not question.is_active:
        raise ValueError("Invalid question for responder gender.")

    # do not repeat questions
    already = AskedQuestion.objects.filter(
        room=room,
        asker=asker,
        question=question
    ).exists()

    if already:
        raise ValueError("Question already asked.")

    # ordering
    order = AskedQuestion.objects.filter(room=room).count() + 1

    aq = AskedQuestion.objects.create(
        room=room,
        order=order,
        asker=asker,
        responder=partner,
        question=question,
        asked_at=timezone.now(),
    )

    # increment ask count
    asker.ask_count += 1
    asker.save(update_fields=["ask_count"])

    room.pending = aq
    room.save(update_fields=["pending"])

    return aq


@transaction.atomic
def answer_pending(room: Room, responder: Player, answer: str):
    if room.status != "ACTIVE":
        raise ValueError("Room not active.")

    if not room.pending:
        raise ValueError("No pending question.")

    aq = room.pending

    # only the correct responder can answer
    if aq.responder_id != responder.id:
        raise ValueError("Not your question to answer.")

    aq.answer = answer
    aq.answered_at = timezone.now()
    aq.save(update_fields=["answer", "answered_at"])

    # turn switches to responder
    room.pending = None
    room.current_asker = responder
    room.save(update_fields=["pending", "current_asker"])

    # finish if both reached cap
    players = list(room.players.all())
    if all(p.ask_count >= room.question_cap for p in players):
        room.status = "FINISHED"
        room.save(update_fields=["status"])

    return aq
