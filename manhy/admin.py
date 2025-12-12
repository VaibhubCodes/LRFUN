# =========================
# manhy/admin.py
# =========================
from django.contrib import admin
from django.utils.html import format_html

from .models import Room, Player, Question, AskedQuestion


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("id", "for_gender", "short_text", "is_active")
    list_filter = ("for_gender", "is_active")
    search_fields = ("text",)
    actions = ("activate_questions", "deactivate_questions")

    def short_text(self, obj):
        t = obj.text or ""
        return t[:70] + ("…" if len(t) > 70 else "")
    short_text.short_description = "Question"

    def activate_questions(self, request, queryset):
        queryset.update(is_active=True)
    activate_questions.short_description = "Activate selected questions"

    def deactivate_questions(self, request, queryset):
        queryset.update(is_active=False)
    deactivate_questions.short_description = "Deactivate selected questions"


class PlayerInline(admin.TabularInline):
    model = Player
    extra = 0
    readonly_fields = ("user", "gender", "ask_count", "joined_at")
    can_delete = False


class AskedQuestionInline(admin.TabularInline):
    model = AskedQuestion
    extra = 0
    readonly_fields = (
        "order",
        "asker",
        "responder",
        "question",
        "asked_at",
        "answer",
        "answered_at",
    )
    can_delete = False
    show_change_link = True


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "code",
        "status",
        "question_cap",
        "created_by",
        "players_count",
        "current_asker",
        "pending",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("code", "created_by__username", "created_by__display_name")
    readonly_fields = ("code", "created_by", "created_at", "players_count", "pending", "current_asker", "status")

    inlines = [PlayerInline, AskedQuestionInline]

    def players_count(self, obj):
        return obj.players.count()
    players_count.short_description = "Players"

    actions = ("mark_waiting", "mark_active", "mark_finished", "clear_pending")

    def mark_waiting(self, request, queryset):
        queryset.update(status="WAITING", current_asker=None, pending=None)
    mark_waiting.short_description = "Force set WAITING (clears turn + pending)"

    def mark_active(self, request, queryset):
        queryset.update(status="ACTIVE")
    mark_active.short_description = "Force set ACTIVE"

    def mark_finished(self, request, queryset):
        queryset.update(status="FINISHED", pending=None)
    mark_finished.short_description = "Force set FINISHED (clears pending)"

    def clear_pending(self, request, queryset):
        queryset.update(pending=None)
    clear_pending.short_description = "Clear pending question only"


@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ("id", "room", "user", "gender", "ask_count", "joined_at")
    list_filter = ("gender", "joined_at")
    search_fields = ("room__code", "user__username", "user__display_name")
    readonly_fields = ("room", "user", "gender", "joined_at")


@admin.register(AskedQuestion)
class AskedQuestionAdmin(admin.ModelAdmin):
    list_display = ("id", "room", "order", "asker", "responder", "answer", "asked_at", "answered_at")
    list_filter = ("answer", "asked_at", "room__code")
    search_fields = ("room__code", "question__text", "asker__user__display_name", "responder__user__display_name")
    readonly_fields = ("room", "order", "asker", "responder", "question", "asked_at", "answered_at")
