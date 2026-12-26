from unittest import mock

import httpx
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Gift, Note

GATEWAY = "http://sprite.internal/v1/gateway/openrouter/conn_test/v1"


def completion(text):
    request = httpx.Request("POST", GATEWAY)
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]}, request=request)


@override_settings(MODEL_BASE_URL=GATEWAY, MODEL_NAME="test/model")
class WorkshopTests(TestCase):
    def setUp(self):
        self.gift = Gift.objects.create(item="odd sock", giver="Uncle Crumpet", recipient="Tabitha")

    def model_says(self, *answers):
        patcher = mock.patch("workshop.elves.httpx.post", side_effect=answers)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def make_note(self):
        return Note.objects.create(gift=self.gift, text="Dear Uncle", elf="Brenda")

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

    def test_good_draft_passes_and_no_key_is_sent(self):
        post = self.model_says(completion("Dear Uncle"), completion("PASS\nTolerable."))
        note = self.gift.draft_note()
        self.assertEqual((note.text, note.foreman_remark), ("Dear Uncle", "Tolerable."))
        self.assertEqual(note.status, Note.Status.DRAFTED)
        self.assertEqual(post.call_args.args[0], f"{GATEWAY}/chat/completions")
        self.assertNotIn("headers", post.call_args.kwargs)

    def test_dull_draft_is_rewritten_once(self):
        post = self.model_says(
            completion("Dull"), completion("REDO\nI fell asleep."), completion("Sparkly")
        )
        note = self.gift.draft_note()
        self.assertEqual((note.text, note.rejected_draft), ("Sparkly", "Dull"))
        self.assertEqual(post.call_count, 3)

    def test_second_draft_request_reuses_the_note(self):
        post = self.model_says()
        note = self.make_note()
        self.assertEqual(self.gift.draft_note(), note)
        post.assert_not_called()

    def test_model_failures_leave_the_gift_waiting(self):
        request = httpx.Request("POST", GATEWAY)
        failures = [
            httpx.ConnectError("down"),
            httpx.Response(403, text="denied", request=request),
            httpx.Response(200, text="<html>", request=request),
            completion(""),
        ]
        self.model_says(*failures)
        for _ in failures:
            response = self.client.post(
                reverse("draft_note", args=[self.gift.pk]), headers={"accept": "application/json"}
            )
            self.assertEqual(response.status_code, 502)
            self.assertTrue(response.json()["error"])
        self.assertIn(self.gift, Gift.objects.waiting())

    def test_first_decision_wins(self):
        note = self.make_note()
        self.client.post(reverse("approve_note", args=[note.pk]))
        self.client.post(reverse("reject_note", args=[note.pk]))
        note.refresh_from_db()
        self.assertEqual(note.status, Note.Status.APPROVED)
        self.assertIsNotNone(note.decided_at)

    def test_decisions_need_a_post(self):
        note = self.make_note()
        self.assertEqual(self.client.get(reverse("approve_note", args=[note.pk])).status_code, 405)

    def test_model_text_is_escaped(self):
        note = self.make_note()
        Note.objects.filter(pk=note.pk).update(text="<script>alert(1)</script>")
        self.assertNotContains(self.client.get("/"), "<script>alert")
