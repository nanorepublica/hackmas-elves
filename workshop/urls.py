from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("gifts/", views.add_gift, name="add_gift"),
    path("gifts/<int:gift_id>/advance/", views.advance_note, name="advance_note"),
    path("notes/<int:note_id>/approve/", views.approve_note, name="approve_note"),
    path("notes/<int:note_id>/reject/", views.reject_note, name="reject_note"),
    path("notes/<int:note_id>/deliver/", views.deliver_note, name="deliver_note"),
]
