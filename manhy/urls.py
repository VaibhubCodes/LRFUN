# =========================
# manhy/urls.py
# =========================
from django.urls import path
from .views import (
    CreateRoomView,
    JoinRoomView,
    RoomStateView,
    NextQuestionsView,
    ChooseQuestionView,
    AnswerView,
    ResultsView,
)

urlpatterns = [
    path("rooms/create/", CreateRoomView.as_view(), name="manhy-room-create"),
    path("rooms/<str:code>/join/", JoinRoomView.as_view(), name="manhy-room-join"),
    path("rooms/<str:code>/state/", RoomStateView.as_view(), name="manhy-room-state"),
    path("rooms/<str:code>/next/", NextQuestionsView.as_view(), name="manhy-room-next"),
    path("rooms/<str:code>/choose/", ChooseQuestionView.as_view(), name="manhy-room-choose"),
    path("rooms/<str:code>/answer/", AnswerView.as_view(), name="manhy-room-answer"),
    path("rooms/<str:code>/results/", ResultsView.as_view(), name="manhy-room-results"),
]
