# =========================
# ✅ UPDATED: manhy/models.py
# =========================
import random
import string
from django.db import models
from django.conf import settings
from django.utils import timezone

def generate_room_code(length=6):
    alphabet = string.ascii_uppercase + string.digits
    return "".join(random.choice(alphabet) for _ in range(length))

class Question(models.Model):
    # ✅ Added "A" = Any
    FOR_GENDER = (
        ("M", "Male"),
        ("F", "Female"),
        ("A", "Any"),
    )
    text = models.TextField()
    for_gender = models.CharField(max_length=1, choices=FOR_GENDER)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.for_gender}: {self.text[:40]}"

class Room(models.Model):
    STATUS = (
        ("WAITING", "Waiting"),
        ("ACTIVE", "Active"),
        ("FINISHED", "Finished"),
    )

    code = models.CharField(max_length=10, unique=True, default=generate_room_code)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_rooms")
    question_cap = models.PositiveIntegerField(default=10)

    status = models.CharField(max_length=10, choices=STATUS, default="WAITING")

    current_asker = models.ForeignKey("Player", on_delete=models.SET_NULL, null=True, blank=True, related_name="turn_rooms")
    pending = models.OneToOneField("AskedQuestion", on_delete=models.SET_NULL, null=True, blank=True, related_name="pending_in_room")

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Room {self.code}"

class Player(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="players")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="manhy_players")

    gender = models.CharField(max_length=1, choices=(("M","Male"),("F","Female")))
    ask_count = models.PositiveIntegerField(default=0)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("room", "user")

    def __str__(self):
        return f"{self.user.display_name} in {self.room.code}"

class AskedQuestion(models.Model):
    ANSWERS = (
        ("MAYBE", "Maybe"),
        ("NO", "No"),
        ("YES", "Yes"),
        ("HELL_YES", "Hell Yes"),
    )

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="asked")
    order = models.PositiveIntegerField()

    asker = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="asked_by_me")
    responder = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="asked_to_me")

    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    asked_at = models.DateTimeField(default=timezone.now)

    answer = models.CharField(max_length=20, choices=ANSWERS, null=True, blank=True)
    answered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.room.code} #{self.order}"
