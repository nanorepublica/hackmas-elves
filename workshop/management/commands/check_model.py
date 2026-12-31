from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from workshop.elves import ask_model
from workshop.gateway import GatewayError


class Command(BaseCommand):
    help = "Send one tiny message through the model connector."

    def handle(self, *args, **options):
        try:
            answer = ask_model("You are a cheerful elf.", "Say hello in five words.")
        except GatewayError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"{settings.MODEL_NAME} says: {answer}"))
