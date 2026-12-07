import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


def new_room():
    return "co-" + uuid.uuid4().hex[:16]


class Meeting(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Запланировано"
        LIVE = "live", "Идёт сейчас"
        ENDED = "ended", "Завершено"

    title = models.CharField("Тема", max_length=200)
    description = models.TextField("Повестка", blank=True)
    scheduled_at = models.DateTimeField("Начало")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                   related_name="organized_meetings", verbose_name="Организатор")
    invitees = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="required_meetings",
                                      verbose_name="Обязаны присутствовать")
    room_name = models.CharField(max_length=40, unique=True, default=new_room, editable=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SCHEDULED)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    recording = models.FileField("Запись", upload_to="recordings/", blank=True)
    recording_state = models.CharField(max_length=12, blank=True, default="", choices=[
        ("", "Нет записи"), ("recording", "Идёт запись"), ("processing", "Обработка в MP4"),
        ("ready", "Готово"), ("failed", "Не удалось сконвертировать")])

    class Meta:
        ordering = ["-scheduled_at"]
        verbose_name = "совещание"
        verbose_name_plural = "совещания"

    def __str__(self):
        return self.title

    @property
    def recording_ext(self):
        return self.recording.name.rsplit(".", 1)[-1].lower() if self.recording else ""

    def can_manage(self, user):
        return user.is_superuser or user == self.created_by

    def can_view(self, user):
        return self.can_manage(user) or user.is_staff or self.invitees.filter(pk=user.pk).exists()


class Attendance(models.Model):
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="attendances")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    first_joined = models.DateTimeField(null=True, blank=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    seconds = models.PositiveIntegerField(default=0)
    is_online = models.BooleanField(default=False)

    class Meta:
        unique_together = ("meeting", "user")

    def touch(self, online=True):
        """Накопить время присутствия по сигналу «я здесь»."""
        now = timezone.now()
        if self.last_seen and self.is_online:
            delta = (now - self.last_seen).total_seconds()
            self.seconds += int(min(delta, settings.PRESENCE_TIMEOUT))
        if not self.first_joined:
            self.first_joined = now
        self.last_seen = now
        self.is_online = online
        self.save()

    @property
    def online_now(self):
        if not (self.is_online and self.last_seen):
            return False
        return timezone.now() - self.last_seen < timedelta(seconds=settings.PRESENCE_TIMEOUT)

    @property
    def minutes(self):
        return round(self.seconds / 60)
