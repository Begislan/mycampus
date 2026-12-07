import io
import json
import re
import secrets

import qrcode
import qrcode.image.svg
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .models import MAX_CARD_LENGTH, Board, Card, Column

CODE_RE = re.compile(r"^[A-Z0-9]{4,12}$")


# ---------- помощники ----------

def _session_key(board):
    return f"p_{board.code}"


def get_participant(request, board):
    """Участник доски из сессии: {'token': ..., 'name': ...} или None."""
    data = request.session.get(_session_key(board))
    if isinstance(data, dict) and data.get("token") and data.get("name"):
        return data
    return None


def is_organizer(request, board):
    u = request.user
    return u.is_authenticated and (u.is_superuser or board.owner_id == u.id)


def clean_name(raw):
    name = " ".join((raw or "").split())
    if len(name) < 5 or len(name.split(" ")) < 2 or len(name) > 80:
        return None
    return name


def json_body(request):
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def bad(message, status=400):
    return JsonResponse({"error": message}, status=status)


def build_state(request, board, participant):
    token = participant["token"] if participant else None
    organizer = is_organizer(request, board)
    columns = list(board.columns.all())
    cards = Card.objects.filter(column__board=board).order_by("created", "id")
    return {
        "board": {"title": board.title, "code": board.code},
        "organizer": organizer,
        "me": participant["name"] if participant else "",
        "columns": [{"id": c.id, "title": c.title} for c in columns],
        "cards": [
            {
                "id": c.id,
                "column": c.column_id,
                "text": c.text,
                "author": c.author_name,
                "mine": bool(token) and secrets.compare_digest(c.author_token, token),
            }
            for c in cards
        ],
    }


def api_context(request, code):
    """Общая проверка для API: доска + участник. Возвращает (board, participant) или (None, JsonResponse)."""
    board = get_object_or_404(Board, code=code.upper())
    participant = get_participant(request, board)
    if not participant:
        return None, bad("Сначала присоединитесь к доске и укажите ФИО.", 403)
    return board, participant


# ---------- страницы ----------

def home(request):
    boards = Board.objects.filter(owner=request.user) if request.user.is_authenticated else []
    return render(request, "boards/home.html", {"boards": boards})


@require_POST
def join(request):
    code = (request.POST.get("code") or "").strip().upper()
    if not CODE_RE.match(code):
        messages.error(request, "Код состоит из латинских букв и цифр. Проверьте и введите ещё раз.")
        return redirect("home")
    if not Board.objects.filter(code=code).exists():
        messages.error(request, f"Доска с кодом {code} не найдена. Проверьте код.")
        return redirect("home")
    return redirect("board", code=code)


@login_required
@require_POST
def create_board(request):
    title = " ".join((request.POST.get("title") or "").split())[:80] or "Новая доска"
    with transaction.atomic():
        board = Board.objects.create(title=title, owner=request.user)
        board.add_default_columns()
    return redirect("board", code=board.code)


def board_view(request, code):
    board = get_object_or_404(Board, code=code.upper())
    participant = get_participant(request, board)
    if not participant:
        return render(request, "boards/name.html", {"board": board, "error": None, "name": ""})
    return render(
        request,
        "boards/board.html",
        {
            "board": board,
            "participant": participant,
            "organizer": is_organizer(request, board),
            "join_url": request.build_absolute_uri(reverse("board", args=[board.code])),
        },
    )


@require_POST
def enter_board(request, code):
    board = get_object_or_404(Board, code=code.upper())
    raw = request.POST.get("name", "")
    name = clean_name(raw)
    if not name:
        return render(
            request, "boards/name.html", {"board": board, "error": "Введите фамилию и имя полностью.", "name": raw}, status=400
        )
    current = get_participant(request, board)
    token = current["token"] if current else secrets.token_urlsafe(24)
    request.session[_session_key(board)] = {"token": token, "name": name}
    return redirect("board", code=board.code)


@require_GET
def qr_svg(request, code):
    board = get_object_or_404(Board, code=code.upper())
    url = request.build_absolute_uri(reverse("board", args=[board.code]))
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=1)
    buf = io.BytesIO()
    img.save(buf)
    return HttpResponse(buf.getvalue(), content_type="image/svg+xml")


# ---------- JSON API ----------

@require_GET
def api_state(request, code):
    board, participant = api_context(request, code)
    if board is None:
        return participant
    return JsonResponse(build_state(request, board, participant))


@require_POST
def api_cards(request, code):
    board, participant = api_context(request, code)
    if board is None:
        return participant
    data = json_body(request)
    if data is None:
        return bad("Некорректный запрос.")
    text = (data.get("text") or "").strip()
    if not text:
        return bad("Текст карточки не может быть пустым.")
    column = board.columns.filter(pk=data.get("column")).first()
    if column is None:
        return bad("Такой колонки нет.")
    Card.objects.create(
        column=column,
        text=text[:MAX_CARD_LENGTH],
        author_name=participant["name"],
        author_token=participant["token"],
    )
    return JsonResponse(build_state(request, board, participant), status=201)


@require_http_methods(["PATCH", "DELETE"])
def api_card(request, code, pk):
    board, participant = api_context(request, code)
    if board is None:
        return participant
    card = get_object_or_404(Card, pk=pk, column__board=board)
    mine = secrets.compare_digest(card.author_token, participant["token"])

    if request.method == "DELETE":
        # Удалить может автор или организатор. Править текст и переносить: только автор.
        if not (mine or is_organizer(request, board)):
            return bad("Это чужая карточка: удалить её может только автор.", 403)
        card.delete()
        return JsonResponse(build_state(request, board, participant))

    if not mine:
        return bad("Это чужая карточка: менять её может только автор.", 403)
    data = json_body(request)
    if data is None:
        return bad("Некорректный запрос.")
    if "text" in data:
        text = (data.get("text") or "").strip()
        if not text:
            return bad("Текст карточки не может быть пустым.")
        card.text = text[:MAX_CARD_LENGTH]
    if "column" in data:
        column = board.columns.filter(pk=data.get("column")).first()
        if column is None:
            return bad("Такой колонки нет.")
        card.column = column
    card.save()
    return JsonResponse(build_state(request, board, participant))


@require_http_methods(["POST", "DELETE"])
def api_settings(request, code):
    board, participant = api_context(request, code)
    if board is None:
        return participant
    if not is_organizer(request, board):
        return bad("Настройки доступны только организатору.", 403)

    if request.method == "DELETE":
        board.delete()
        return JsonResponse({"deleted": True})

    data = json_body(request)
    if data is None:
        return bad("Некорректный запрос.")
    title = " ".join((data.get("title") or "").split())[:80]
    cols = data.get("columns")
    if not title:
        return bad("Введите название доски.")
    if not isinstance(cols, list) or not cols or len(cols) > 20:
        return bad("Нужна хотя бы одна колонка (не больше 20).")

    existing = {c.id: c for c in board.columns.all()}
    keep_ids = set()
    prepared = []
    for item in cols:
        col_title = " ".join(str((item or {}).get("title") or "").split())[:60]
        if not col_title:
            return bad("У каждой колонки должно быть название.")
        cid = (item or {}).get("id")
        if cid is not None:
            if cid not in existing:
                return bad("Неизвестная колонка.")
            keep_ids.add(cid)
        prepared.append((cid, col_title))

    for cid, col in existing.items():
        if cid not in keep_ids and col.cards.exists():
            return bad(f"В колонке «{col.title}» есть карточки. Сначала удалите их.")

    with transaction.atomic():
        board.title = title
        board.save(update_fields=["title"])
        for cid, col in existing.items():
            if cid not in keep_ids:
                col.delete()
        for position, (cid, col_title) in enumerate(prepared):
            if cid is None:
                Column.objects.create(board=board, title=col_title, position=position)
            else:
                Column.objects.filter(pk=cid).update(title=col_title, position=position)
    return JsonResponse(build_state(request, board, participant))
