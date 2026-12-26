from django.urls import path

from . import views
from .models import Note

urlpatterns = [
    path("", views.index, name="index"),
    path("gifts/", views.add_gift, name="add_gift"),
    path("gifts/<int:gift_id>/draft/", views.draft_note, name="draft_note"),
    path(
        "notes/<int:note_id>/approve/",
        views.decide_note,
        {"status": Note.Status.APPROVED},
        name="approve_note",
    ),
    path(
        "notes/<int:note_id>/reject/",
        views.decide_note,
        {"status": Note.Status.REJECTED},
        name="reject_note",
    ),
]
