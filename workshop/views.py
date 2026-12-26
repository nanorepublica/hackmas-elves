from django import forms
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from .elves import ModelError, load_elves
from .models import Gift, Note


class GiftForm(forms.ModelForm):
    class Meta:
        model = Gift
        fields = ["item", "giver", "recipient"]


def show_workshop(request, form, status=200):
    writers, foreman = load_elves()
    context = {
        "form": form,
        "writers": writers,
        "foreman": foreman,
        "waiting": Gift.objects.waiting(),
        "drafted": Note.objects.with_status(Note.Status.DRAFTED),
        "approved": Note.objects.with_status(Note.Status.APPROVED),
        "rejected": Note.objects.with_status(Note.Status.REJECTED),
    }
    return render(request, "workshop/index.html", context, status=status)


@require_safe
def index(request):
    return show_workshop(request, GiftForm())


@require_POST
def add_gift(request):
    form = GiftForm(request.POST)
    if not form.is_valid():
        return show_workshop(request, form, status=422)
    gift = form.save()
    messages.success(request, f"Ho ho ho! Added {gift}.")
    return redirect("index")


@require_POST
def draft_note(request, gift_id):
    """JSON for the page's script, a redirect for a plain button press."""
    gift = get_object_or_404(Gift, pk=gift_id)
    error = ""
    try:
        gift.draft_note()
    except ModelError as model_error:
        error = str(model_error)
    if request.headers.get("Accept") == "application/json":
        return JsonResponse({"error": error}, status=502 if error else 200)
    if error:
        messages.error(request, f"The elves are stuck. {error}")
    return redirect("index")


@require_POST
def decide_note(request, note_id, status):
    note = get_object_or_404(Note, pk=note_id)
    if note.decide(status):
        messages.success(request, f"{note.get_status_display()}: {note.gift}.")
    else:
        messages.error(request, f"That note was already {note.status}.")
    return redirect("index")
