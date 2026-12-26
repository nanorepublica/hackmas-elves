import json

from django.conf import settings
from django.core.management.base import BaseCommand

from workshop.models import Gift


class Command(BaseCommand):
    help = "Load the made-up gifts. Safe to run twice."

    def handle(self, *args, **options):
        gifts = json.loads(settings.SEED_FILE.read_text())
        added = 0
        for gift in gifts:
            if not Gift.objects.filter(**gift).exists():
                Gift.objects.create(**gift)
                added += 1
        self.stdout.write(self.style.SUCCESS(f"Added {added} of {len(gifts)} gifts."))
