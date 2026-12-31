from django import forms
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from . import post
from .elves import load_elves, load_roster
from .gateway import GatewayError
from .models import Gift, Note


class GiftForm(forms.ModelForm):
    class Meta:
        model = Gift
        fields = ["item", "giver", "recipient"]


class ApprovalForm(forms.Form):
    email = forms.EmailField(required=False)


def show_workshop(request, form, status=200):
    writers, foreman = load_elves()
    ticker = load_roster().get("ticker", [])
    context = {
        "form": form,
        "writers": writers,
        "foreman": foreman,
        "ticker": ticker,
        # Longer tickers take longer, so the reading speed stays the same.
        "ticker_seconds": 8 + 4 * len(ticker),
        "mail_is_open": post.mail_is_open(),
        "waiting": Gift.objects.waiting(),
        "drafted": Note.objects.with_status(Note.Status.DRAFTED),
        "approved": Note.objects.with_status(Note.Status.APPROVED),
        "rejected": Note.objects.with_status(Note.Status.REJECTED),
    }
    return render(request, "workshop/index.html", context, status=status)


def wants_json(request):
    return request.headers.get("Accept") == "application/json"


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
def advance_note(request, gift_id):
    """One step for the page's show, or every step for a plain button press."""
    gift = get_object_or_404(Gift, pk=gift_id)
    try:
        note = gift.advance_note()
        while not wants_json(request) and not note.is_finished:
            note.advance()
    except GatewayError as error:
        if wants_json(request):
            return JsonResponse({"error": str(error)}, status=502)
        messages.error(request, f"The elves are stuck. {error}")
        return redirect("index")
    if not wants_json(request):
        return redirect("index")
    # A note that was sent back shows the draft the foreman is throwing.
    return JsonResponse(
        {
            "status": note.status,
            "text": note.text,
            "remark": note.foreman_remark,
            "scores": note.scores,
        }
    )


def finish(request, problems):
    for problem in problems:
        messages.error(request, problem)
    if wants_json(request):
        return JsonResponse({"problems": problems})
    return redirect("index")


@require_POST
def approve_note(request, note_id):
    form = ApprovalForm(request.POST)
    if not form.is_valid():
        return finish(request, ["That email address does not look right. Nothing was sent."])
    email = form.cleaned_data["email"]
    if email and not post.mail_is_open():
        return finish(request, ["The elf post office is closed. Nothing was sent."])
    return decide(request, note_id, Note.Status.APPROVED, email)


@require_POST
def reject_note(request, note_id):
    return decide(request, note_id, Note.Status.REJECTED)


def decide(request, note_id, status, email=""):
    note = get_object_or_404(Note, pk=note_id)
    if not note.decide(status, email):
        return finish(request, [f"That note was already {note.get_status_display().lower()}."])
    return finish(request, note.deliver())


@require_POST
def deliver_note(request, note_id):
    """Try again after Box or the post office failed."""
    return finish(request, get_object_or_404(Note, pk=note_id).deliver())
