"""Where decided letters go: Box for the archive, AgentMail for real email."""

import json
import re
from urllib.parse import quote

from django.conf import settings
from django.template.loader import render_to_string

from . import gateway
from .gateway import GatewayError


def box_is_open():
    return bool(settings.BOX_BASE_URL)


def mail_is_open():
    return bool(settings.MAIL_BASE_URL and settings.MAIL_INBOX)


def box_folder(name):
    """The folder's ID, creating it on first use."""
    try:
        folder = gateway.post(
            f"{settings.BOX_BASE_URL}/2.0/folders", json={"name": name, "parent": {"id": "0"}}
        )
        return folder["id"]
    except GatewayError as error:
        if error.status != 409:
            raise
        try:
            return error.body["context_info"]["conflicts"][0]["id"]
        except (LookupError, TypeError):
            raise error from None
    except (LookupError, TypeError) as error:
        raise GatewayError("Box answered, but not with a folder.") from error


def save_to_box(note):
    folder = "Nice list" if note.status == note.Status.APPROVED else "Naughty list"
    title = re.sub(r"[^\w' -]+", "", f"{note.gift.item} from {note.gift.giver}")[:120].strip()
    attributes = {
        "name": f"{note.decided_at:%Y-%m-%d %H%M%S} {title}.txt",
        "parent": {"id": box_folder(folder)},
    }
    try:
        gateway.post(
            # Fly sends /upload to Box's separate upload host.
            f"{settings.BOX_BASE_URL}/upload/files/content",
            # Box needs the attributes before the file. httpx keeps this order.
            data={"attributes": json.dumps(attributes)},
            files={
                "file": (
                    "letter.txt",
                    render_to_string("workshop/letter.txt", {"note": note}).encode(),
                    "text/plain",
                )
            },
        )
    except GatewayError as error:
        # The name is unique to this note, so a clash means it is already there.
        if error.status != 409:
            raise


def send_email(note):
    gateway.post(
        f"{settings.MAIL_BASE_URL}/v0/inboxes/{quote(settings.MAIL_INBOX, safe='@')}/messages/send",
        json={
            "to": note.email,
            "subject": f"A thank-you note from {note.gift.recipient}, by elf post 🧝",
            "text": f"{note.text}\n\n--\nWritten by {note.elf}, an AI elf.",
            "html": render_to_string("workshop/email.html", {"note": note}),
        },
    )
