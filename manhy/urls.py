from django.urls import path
from .views import (
    CreateRoomView, JoinRoomView, RoomStateView,
    NextQuestionsView, ChooseQuestionView, AnswerView, ResultsView
)

urlpatterns = [
    path("rooms/create/", CreateRoomView.as_view()),
    path("rooms/<str:code>/join/", JoinRoomView.as_view()),
    path("rooms/<str:code>/state/", RoomStateView.as_view()),

    path("rooms/<str:code>/next/", NextQuestionsView.as_view()),
    path("rooms/<str:code>/choose/", ChooseQuestionView.as_view()),
    path("rooms/<str:code>/answer/", AnswerView.as_view()),
    path("rooms/<str:code>/results/", ResultsView.as_view()),
]
