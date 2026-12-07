import secrets

from django.conf import settings
from django.db import models

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # без похожих символов: 0/O, 1/I
DEFAULT_COLUMNS = ["Идеи", "В работе", "Готово"]
MAX_CARD_LENGTH = 500


def generate_code():
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if not Board.objects.filter(code=code).exists():
            return code


class Board(models.Model):
    code = models.CharField("код", max_length=12, unique=True, default=generate_code)
    title = models.CharField("название", max_length=80)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="boards", verbose_name="организатор"
    )
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
        verbose_name = "доска"
        verbose_name_plural = "доски"

    def __str__(self):
        return f"{self.title} ({self.code})"

    def add_default_columns(self):
        for i, title in enumerate(DEFAULT_COLUMNS):
            Column.objects.create(board=self, title=title, position=i)


class Column(models.Model):
    board = models.ForeignKey(Board, on_delete=models.CASCADE, related_name="columns")
    title = models.CharField("название", max_length=60)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "колонка"
        verbose_name_plural = "колонки"

    def __str__(self):
        return self.title


class Card(models.Model):
    column = models.ForeignKey(Column, on_delete=models.CASCADE, related_name="cards")
    text = models.CharField("текст", max_length=MAX_CARD_LENGTH)
    author_name = models.CharField("ФИО автора", max_length=80)
    # Секретный токен браузера автора. Наружу не отдаётся, по нему проверяется право редактировать.
    author_token = models.CharField(max_length=64, db_index=True, editable=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created", "id"]
        verbose_name = "карточка"
        verbose_name_plural = "карточки"

    def __str__(self):
        return f"{self.author_name}: {self.text[:40]}"
