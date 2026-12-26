from django.db import models

from . import elves


class GiftQuerySet(models.QuerySet):
    def waiting(self):
        return self.filter(note=None)


class Gift(models.Model):
    item = models.CharField("gift", max_length=120)
    giver = models.CharField("from", max_length=80)
    recipient = models.CharField("for", max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = GiftQuerySet.as_manager()

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"{self.item} from {self.giver} for {self.recipient}"

    def draft_note(self):
        """An elf writes, the foreman inspects, and a dull note is rewritten once."""
        existing = Note.objects.filter(gift=self).first()
        if existing:
            return existing
        writers, foreman = elves.load_elves()
        writer = writers[self.pk % len(writers)]
        text = elves.write_note(writer, self)
        passed, remark = elves.inspect_note(foreman, self, text)
        rejected_draft = ""
        if not passed:
            rejected_draft = text
            text = elves.write_note(writer, self, dull_draft=text, complaint=remark)
        # get_or_create: a double tap must not make two notes for one gift.
        note, _ = Note.objects.get_or_create(
            gift=self,
            defaults={
                "text": text,
                "elf": writer.name,
                "foreman_remark": remark,
                "rejected_draft": rejected_draft,
            },
        )
        return note


class NoteQuerySet(models.QuerySet):
    def with_status(self, status):
        return self.filter(status=status).select_related("gift")


class Note(models.Model):
    class Status(models.TextChoices):
        DRAFTED = "drafted"
        APPROVED = "approved"
        REJECTED = "rejected"

    gift = models.OneToOneField(Gift, on_delete=models.CASCADE)
    text = models.TextField()
    elf = models.CharField(max_length=80)
    foreman_remark = models.CharField(max_length=300)
    rejected_draft = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.DRAFTED)
    decided_at = models.DateTimeField(null=True, blank=True)

    objects = NoteQuerySet.as_manager()

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"Note for {self.gift} ({self.status})"

    def decide(self, status):
        """Record a human decision. The first one wins; returns False if already decided."""
        updated = Note.objects.filter(pk=self.pk, status=self.Status.DRAFTED).update(
            status=status, decided_at=models.functions.Now()
        )
        self.refresh_from_db()
        return bool(updated)
