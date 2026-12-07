from django.contrib import admin

from .models import Board, Card, Column


class ColumnInline(admin.TabularInline):
    model = Column
    extra = 0


@admin.register(Board)
class BoardAdmin(admin.ModelAdmin):
    list_display = ("title", "code", "owner", "created")
    search_fields = ("title", "code")
    inlines = [ColumnInline]


@admin.register(Card)
class CardAdmin(admin.ModelAdmin):
    list_display = ("text", "author_name", "column", "created")
    list_filter = ("column__board",)
    search_fields = ("text", "author_name")
