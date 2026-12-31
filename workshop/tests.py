import os
import tempfile
from pathlib import Path
from unittest import mock

import httpx
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .elves import read_verdict
from .models import Gift, Note
from .settings import read_env_file

GATEWAY = "http://sprite.internal/v1/gateway"
JSON = {"accept": "application/json"}


def reply(status=200, **kwargs):
    return httpx.Response(status, request=httpx.Request("POST", GATEWAY), **kwargs)


def completion(text):
    return reply(json={"choices": [{"message": {"content": text}}]})


def verdict(word, remark):
    return completion(
        f"VERDICT: {word}\nTACKINESS: 9\nSINCERITY: 3\nFESTIVENESS: 7\nREMARK: {remark}"
    )


class GatewayTestCase(TestCase):
    def setUp(self):
        self.gift = Gift.objects.create(item="odd sock", giver="Uncle Crumpet", recipient="Tabitha")

    def gateway_says(self, *answers):
        patcher = mock.patch("workshop.gateway.httpx.post", side_effect=answers)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def make_note(self, **fields):
        fields = {"status": Note.Status.DRAFTED, "foreman_remark": "Hmph."} | fields
        return Note.objects.create(gift=self.gift, text="Dear Uncle", elf="Brenda", **fields)


@override_settings(
    MODEL_BASE_URL=GATEWAY, MODEL_NAME="test/model", BOX_BASE_URL="", MAIL_BASE_URL="", MAIL_INBOX=""
)
class WorkshopTests(GatewayTestCase):
    def advance(self, **kwargs):
        return self.client.post(reverse("advance_note", args=[self.gift.pk]), **kwargs)

    def test_added_gift_appears_in_the_list(self):
        data = {"item": "loud tie", "giver": "Granny", "recipient": "Barnaby"}
        response = self.client.post(reverse("add_gift"), data, follow=True)
        self.assertContains(response, "<b>loud tie</b>", html=True)

    def test_incomplete_gift_is_refused(self):
        response = self.client.post(reverse("add_gift"), {"item": "loud tie"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(Gift.objects.count(), 1)

    def test_seeding_twice_adds_each_gift_once(self):
        call_command("seed_gifts", verbosity=0, stdout=mock.Mock())
        count = Gift.objects.count()
        call_command("seed_gifts", verbosity=0, stdout=mock.Mock())
        self.assertEqual(Gift.objects.count(), count)

    def test_each_request_performs_one_act(self):
        post = self.gateway_says(
            completion("Dull"),
            verdict("REDO", "I fell asleep."),
            completion("Sparkly"),
            verdict("REDO", "Fine."),
        )
        acts = [self.advance(headers=JSON).json() for _ in range(4)]
        self.assertEqual(
            [(act["status"], act["text"]) for act in acts],
            [("written", "Dull"), ("sent_back", "Dull"), ("written", "Sparkly"), ("drafted", "Sparkly")],
        )
        self.assertEqual(acts[1]["scores"], {"tackiness": 9, "sincerity": 3, "festiveness": 7})
        self.assertEqual(acts[1]["remark"], "I fell asleep.")
        self.assertNotIn(self.gift, Gift.objects.waiting())
        self.assertNotIn("headers", post.call_args.kwargs)
        # A finished note costs nothing to ask about again.
        self.advance(headers=JSON)
        self.assertEqual(post.call_count, 4)

    def test_plain_button_runs_every_act(self):
        self.gateway_says(completion("Dear Uncle"), verdict("PASS", "Tolerable."))
        self.advance()
        note = Note.objects.get()
        self.assertEqual((note.status, note.foreman_remark), ("drafted", "Tolerable."))

    def test_wandering_verdicts_are_understood(self):
        messy = read_verdict("**Verdict:** redo\n**Tackiness:** 11/10\n**Remark:** \"Bah.\"")
        self.assertEqual((messy.passed, messy.remark), (False, "Bah."))
        self.assertEqual(messy.scores, {"tackiness": 10, "sincerity": None, "festiveness": None})
        self.assertTrue(read_verdict("Lovely stuff").passed)

    def test_model_failures_leave_the_gift_waiting(self):
        failures = [
            httpx.ConnectError("down"),
            reply(403, text="denied"),
            reply(text="<html>"),
            completion(""),
        ]
        self.gateway_says(*failures)
        for _ in failures:
            response = self.advance(headers=JSON)
            self.assertEqual(response.status_code, 502)
            self.assertTrue(response.json()["error"])
        self.assertIn(self.gift, Gift.objects.waiting())

    def test_first_decision_wins(self):
        note = self.make_note()
        self.client.post(reverse("approve_note", args=[note.pk]))
        self.client.post(reverse("reject_note", args=[note.pk]))
        note.refresh_from_db()
        self.assertEqual(note.status, Note.Status.APPROVED)

    def test_unfinished_note_cannot_be_approved(self):
        note = self.make_note(status=Note.Status.WRITTEN)
        self.client.post(reverse("approve_note", args=[note.pk]))
        note.refresh_from_db()
        self.assertEqual(note.status, Note.Status.WRITTEN)

    def test_decisions_need_a_post(self):
        note = self.make_note()
        self.assertEqual(self.client.get(reverse("approve_note", args=[note.pk])).status_code, 405)

    def test_model_text_is_escaped(self):
        note = self.make_note()
        Note.objects.filter(pk=note.pk).update(text="<script>alert(1)</script>")
        self.assertNotContains(self.client.get("/"), "<script>alert")

    def test_closed_post_office_hides_the_email_box_and_refuses_addresses(self):
        note = self.make_note()
        self.assertNotContains(self.client.get("/"), "REAL email")
        self.client.post(reverse("approve_note", args=[note.pk]), {"email": "a@example.com"})
        note.refresh_from_db()
        self.assertEqual(note.status, Note.Status.DRAFTED)


@override_settings(
    BOX_BASE_URL="http://box",
    BOX_UPLOAD_URL="http://box/files/content",
    MAIL_BASE_URL="http://mail",
    MAIL_INBOX="elves@agentmail.to",
)
class DeliveryTests(GatewayTestCase):
    def decide(self, note, verdict, **data):
        response = self.client.post(reverse(f"{verdict}_note", args=[note.pk]), data, headers=JSON)
        note.refresh_from_db()
        return response.json()["problems"]

    def urls(self, post):
        return [call.args[0] for call in post.call_args_list]

    def test_nice_with_an_address_is_filed_and_emailed(self):
        post = self.gateway_says(reply(201, json={"id": "7"}), reply(201, json={}), reply(json={}))
        note = self.make_note()
        self.assertContains(self.client.get("/"), "REAL email")
        self.assertEqual(self.decide(note, "approve", email="friend@example.com"), [])
        self.assertEqual(
            self.urls(post),
            [
                "http://box/folders",
                "http://box/files/content",
                "http://mail/inboxes/elves@agentmail.to/messages/send",
            ],
        )
        self.assertEqual(post.call_args_list[0].kwargs["json"]["name"], "Nice list")
        self.assertEqual(post.call_args.kwargs["json"]["to"], "friend@example.com")
        self.assertTrue(note.boxed_at)
        self.assertEqual(note.email_status, Note.Email.SENT)
        # Delivering again does nothing.
        self.client.post(reverse("deliver_note", args=[note.pk]))
        self.assertEqual(post.call_count, 3)

    def test_blank_address_and_naughty_notes_send_no_email(self):
        for verdict_name, data in [("approve", {"email": ""}), ("reject", {"email": "a@example.com"})]:
            with self.subTest(verdict_name):
                Note.objects.all().delete()
                post = self.gateway_says(reply(201, json={"id": "7"}), reply(201, json={}))
                self.assertEqual(self.decide(self.make_note(), verdict_name, **data), [])
                self.assertFalse([url for url in self.urls(post) if "mail" in url])

    def test_bad_address_decides_nothing(self):
        post = self.gateway_says()
        note = self.make_note()
        self.assertTrue(self.decide(note, "approve", email="not an address"))
        self.assertEqual(note.status, Note.Status.DRAFTED)
        post.assert_not_called()

    def test_existing_box_folder_is_reused(self):
        conflict = reply(409, json={"context_info": {"conflicts": [{"id": "42"}]}})
        post = self.gateway_says(conflict, reply(201, json={}))
        note = self.make_note()
        self.assertEqual(self.decide(note, "reject"), [])
        self.assertIn('"id": "42"', post.call_args.kwargs["data"]["attributes"])

    def test_failures_keep_the_verdict_and_can_be_retried(self):
        self.gateway_says(reply(403, text="no"), reply(403, text="no"))
        note = self.make_note()
        self.assertEqual(len(self.decide(note, "approve", email="a@example.com")), 2)
        self.assertEqual((note.status, note.email_status), ("approved", "waiting"))
        self.assertContains(self.client.get("/"), "File in Box and send email")
        self.gateway_says(reply(201, json={"id": "7"}), reply(201, json={}), reply(json={}))
        self.client.post(reverse("deliver_note", args=[note.pk]))
        note.refresh_from_db()
        self.assertEqual(note.email_status, Note.Email.SENT)

    def test_address_without_http_is_explained_and_sends_nothing(self):
        note = self.make_note()
        with override_settings(BOX_BASE_URL="sprite.internal/box", MAIL_BASE_URL="sprite.internal/mail"):
            problems = self.decide(note, "approve", email="a@example.com")
        self.assertEqual(len(problems), 2)
        self.assertIn("must start with http://", problems[0])
        self.assertIn("sprite.internal/box/folders", problems[0])
        self.assertEqual(note.email_status, Note.Email.WAITING)

    def test_env_file_quotes_are_ignored(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ):
            env_file = Path(folder, ".env")
            env_file.write_text("ELF_A=\"http://a\"\nELF_B='http://b'\nELF_C=http://c\n")
            read_env_file(env_file)
            values = [os.environ[f"ELF_{letter}"] for letter in "ABC"]
        self.assertEqual(values, ["http://a", "http://b", "http://c"])

    def test_timed_out_email_warns_it_may_have_gone(self):
        self.gateway_says(reply(201, json={"id": "7"}), reply(201, json={}), httpx.ReadTimeout("slow"))
        note = self.make_note()
        self.decide(note, "approve", email="a@example.com")
        self.assertEqual(note.email_status, Note.Email.UNSURE)
        self.assertContains(self.client.get("/"), "may already have gone")
