from django.db import models
from django.utils import timezone

from . import elves, post
from .gateway import GatewayError


class GiftQuerySet(models.QuerySet):
    def waiting(self):
        """Gifts whose letter is not finished yet."""
        return self.filter(
            models.Q(note=None) | models.Q(note__status__in=Note.UNFINISHED)
        ).select_related("note")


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

    @property
    def writer(self):
        writers, _ = elves.load_elves()
        return writers[self.pk % len(writers)]

    def advance_note(self):
        """Do one step of the workshop: write, inspect, or rewrite."""
        note = Note.objects.filter(gift=self).first()
        if note:
            note.advance()
            return note
        # get_or_create: a double tap must not make two notes for one gift.
        text = elves.write_note(self.writer, self)
        note, _ = Note.objects.get_or_create(
            gift=self, defaults={"text": text, "elf": self.writer.name}
        )
        return note


class NoteQuerySet(models.QuerySet):
    def with_status(self, status):
        return self.filter(status=status).select_related("gift")


class Note(models.Model):
    class Status(models.TextChoices):
        WRITTEN = "written"  # waiting for the foreman
        SENT_BACK = "sent_back"  # waiting for a rewrite
        DRAFTED = "drafted"  # waiting for a human
        APPROVED = "approved"
        REJECTED = "rejected"

    class Email(models.TextChoices):
        NONE = "none"
        WAITING = "waiting"
        SENDING = "sending"
        SENT = "sent"
        UNSURE = "unsure"

    UNFINISHED = [Status.WRITTEN, Status.SENT_BACK]

    gift = models.OneToOneField(Gift, on_delete=models.CASCADE)
    text = models.TextField()
    elf = models.CharField(max_length=80)
    foreman_remark = models.CharField(max_length=300, blank=True)
    tackiness = models.PositiveSmallIntegerField(null=True, blank=True)
    sincerity = models.PositiveSmallIntegerField(null=True, blank=True)
    festiveness = models.PositiveSmallIntegerField(null=True, blank=True)
    rejected_draft = models.TextField(blank=True)
    rejected_remark = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.WRITTEN)
    decided_at = models.DateTimeField(null=True, blank=True)
    boxed_at = models.DateTimeField(null=True, blank=True)
    email = models.EmailField(blank=True)
    email_status = models.CharField(max_length=10, choices=Email, default=Email.NONE)

    objects = NoteQuerySet.as_manager()

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"Note for {self.gift} ({self.status})"

    @property
    def scores(self):
        return {name: getattr(self, name) for name in elves.SCORES}

    @property
    def has_scores(self):
        return any(score is not None for score in self.scores.values())

    @property
    def is_finished(self):
        return self.status not in self.UNFINISHED

    @property
    def is_decided(self):
        return self.status in (self.Status.APPROVED, self.Status.REJECTED)

    def move(self, from_status, **changes):
        """Change the note only if nobody else moved it first."""
        moved = Note.objects.filter(pk=self.pk, status=from_status).update(**changes)
        self.refresh_from_db()
        return bool(moved)

    def advance(self):
        if self.status == self.Status.WRITTEN:
            self.face_the_foreman()
        elif self.status == self.Status.SENT_BACK:
            text = elves.write_note(
                self.gift.writer,
                self.gift,
                dull_draft=self.rejected_draft,
                complaint=self.rejected_remark,
            )
            self.move(self.Status.SENT_BACK, status=self.Status.WRITTEN, text=text)

    def face_the_foreman(self):
        _, foreman = elves.load_elves()
        verdict = elves.inspect_note(
            foreman, self.gift, self.text, last_chance=bool(self.rejected_draft)
        )
        changes = {"foreman_remark": verdict.remark, **verdict.scores}
        if verdict.passed:
            changes["status"] = self.Status.DRAFTED
        else:
            changes |= {
                "status": self.Status.SENT_BACK,
                "rejected_draft": self.text,
                "rejected_remark": verdict.remark,
            }
        self.move(self.Status.WRITTEN, **changes)

    def decide(self, status, email=""):
        """Record a human decision. The first one wins; returns False if already decided."""
        return self.move(
            self.Status.DRAFTED,
            status=status,
            decided_at=timezone.now(),
            email=email,
            email_status=self.Email.WAITING if email else self.Email.NONE,
        )

    @property
    def needs_box(self):
        return self.is_decided and not self.boxed_at and post.box_is_open()

    @property
    def needs_email(self):
        return self.status == self.Status.APPROVED and self.email_status in (
            self.Email.WAITING,
            self.Email.UNSURE,
        )

    def deliver(self):
        """Archive and email a decided note. Returns a list of problems."""
        problems = []
        if self.needs_box:
            try:
                post.save_to_box(self)
                self.move(self.status, boxed_at=timezone.now())
            except GatewayError as error:
                problems.append(f"Box: {error}")
        if self.needs_email:
            problems += self.send_email()
        return problems

    def send_email(self):
        # Claim it first, so a double tap cannot send two emails.
        claimed = Note.objects.filter(
            pk=self.pk, status=self.Status.APPROVED, email_status=self.email_status
        ).update(email_status=self.Email.SENDING)
        if not claimed:
            self.refresh_from_db()
            return []
        problems = []
        outcome = self.Email.SENT
        try:
            post.send_email(self)
        except GatewayError as error:
            outcome = self.Email.UNSURE if error.unsure else self.Email.WAITING
            problems.append(f"Email: {error}")
        self.move(self.Status.APPROVED, email_status=outcome)
        return problems
