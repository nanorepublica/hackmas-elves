import tomllib
from dataclasses import dataclass
from functools import cache

import httpx
from django.conf import settings


class ModelError(Exception):
    """The model could not be reached, or gave no usable answer."""


@dataclass(frozen=True)
class Elf:
    name: str
    job: str
    face: str
    style: str = ""


@cache
def load_elves():
    with settings.ELVES_FILE.open("rb") as elves_file:
        roster = tomllib.load(elves_file)
    return [Elf(**writer) for writer in roster["writers"]], Elf(**roster["foreman"])


def ask_model(system, user):
    """One chat completion through the Sprites gateway, which adds the key."""
    if not settings.MODEL_BASE_URL or not settings.MODEL_NAME:
        raise ModelError("MODEL_BASE_URL and MODEL_NAME are not set in .env.")
    try:
        response = httpx.post(
            f"{settings.MODEL_BASE_URL.rstrip('/')}/chat/completions",
            json={
                "model": settings.MODEL_NAME,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "max_tokens": 1000,
            },
            timeout=45,
        )
    except httpx.HTTPError as error:
        raise ModelError(f"No answer from the gateway ({type(error).__name__}).") from error
    if response.is_error:
        raise ModelError(f"The gateway said {response.status_code}: {response.text[:200]}")
    try:
        text = response.json()["choices"][0]["message"]["content"]
    except (ValueError, LookupError, TypeError) as error:
        raise ModelError("The gateway answered, but not with a chat completion.") from error
    if not text or not text.strip():
        raise ModelError("The model sent back an empty note.")
    return text.strip()


def describe(gift):
    return f"Gift: {gift.item}\nGiven by: {gift.giver}\nGiven to: {gift.recipient}"


def write_note(elf, gift, dull_draft="", complaint=""):
    system = (
        f"You are {elf.name}, {elf.job}, an elf who writes Christmas thank-you notes. "
        f"Your style: {elf.style}\n"
        "Write the note from the person who received the gift to the person who gave it. "
        "Use 40 to 70 words, plain text, British spelling. Mention the gift. "
        "Be funny and kind, and never rude about the gift or the giver. "
        "Start with 'Dear' and sign off with the receiver's name, not your own. "
        "Reply with the note only."
    )
    user = describe(gift)
    if dull_draft:
        user += (
            f"\n\nYour first draft:\n{dull_draft}"
            f"\n\nThe foreman rejected it: {complaint}\nWrite a better one."
        )
    return ask_model(system, user)


def inspect_note(foreman, gift, text):
    """Return (passed, remark)."""
    system = (
        f"You are {foreman.name}, {foreman.job}, the grumpy foreman of an elf workshop. "
        "Judge a thank-you note. Reject it if it is dull, generic, unkind, "
        "or gets the gift or the names wrong.\n"
        "Reply with exactly two lines. Line 1: PASS or REDO. "
        "Line 2: one grumpy, funny remark of at most 20 words."
    )
    verdict, _, remark = ask_model(system, f"{describe(gift)}\n\nNote:\n{text}").partition("\n")
    passed = "REDO" not in verdict.upper()
    return passed, remark.strip()[:300] or "Hmph."
