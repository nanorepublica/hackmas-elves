import re
import tomllib
from dataclasses import dataclass
from functools import cache

from django.conf import settings

from . import gateway
from .gateway import GatewayError

SCORES = ("tackiness", "sincerity", "festiveness")


@dataclass(frozen=True)
class Elf:
    name: str
    job: str
    face: str
    style: str = ""


@dataclass(frozen=True)
class Verdict:
    passed: bool
    remark: str
    scores: dict


@cache
def load_roster():
    with settings.ELVES_FILE.open("rb") as elves_file:
        return tomllib.load(elves_file)


@cache
def load_elves():
    roster = load_roster()
    return [Elf(**writer) for writer in roster["writers"]], Elf(**roster["foreman"])


def ask_model(system, user):
    """One chat completion."""
    if not settings.MODEL_BASE_URL or not settings.MODEL_NAME:
        raise GatewayError("MODEL_BASE_URL and MODEL_NAME are not set in .env.")
    answer = gateway.post(
        f"{settings.MODEL_BASE_URL}/chat/completions",
        timeout=45,
        json={
            "model": settings.MODEL_NAME,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": 1000,
        },
    )
    try:
        text = answer["choices"][0]["message"]["content"]
    except (LookupError, TypeError) as error:
        raise GatewayError("The gateway answered, but not with a chat completion.") from error
    if not text or not text.strip():
        raise GatewayError("The model sent back an empty note.")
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


def inspect_note(foreman, gift, text, last_chance=False):
    system = (
        f"You are {foreman.name}, {foreman.job}, the grumpy foreman of an elf workshop. "
        "Judge a thank-you note. Reject it if it is dull, generic, unkind, "
        "or gets the gift or the names wrong.\n"
        "Reply with exactly five lines:\n"
        "VERDICT: PASS or REDO\n"
        "TACKINESS: a whole number from 0 to 10\n"
        "SINCERITY: a whole number from 0 to 10\n"
        "FESTIVENESS: a whole number from 0 to 10\n"
        "REMARK: one grumpy, funny remark of at most 20 words"
    )
    if last_chance:
        system += "\nThis is the second draft, so your verdict must be PASS, however grudging."
    verdict = read_verdict(ask_model(system, f"{describe(gift)}\n\nNote:\n{text}"))
    if last_chance:
        return Verdict(True, verdict.remark, verdict.scores)
    return verdict


def read_verdict(answer):
    """Forgiving, because cheap models wander off format."""

    def find(label, pattern):
        match = re.search(rf"{label}\W+({pattern})", answer, re.IGNORECASE)
        return match and match[1].strip()

    scores = {name: find(name, r"\d+") for name in SCORES}
    return Verdict(
        passed=(find("verdict", "pass|redo") or "").lower() != "redo",
        remark=(find("remark", ".+") or "Hmph.").strip("*\"“” ")[:300],
        scores={name: min(int(score), 10) if score else None for name, score in scores.items()},
    )
