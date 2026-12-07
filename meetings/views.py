import hmac
import os

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.mail import send_mass_mail
from django.http import Http404, HttpResponse, HttpResponseForbidden, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .forms import MeetingForm
from . import recording as rec
from .models import Attendance, Meeting


@login_required
def meeting_list(request):
    qs = Meeting.objects.select_related("created_by")
    if not request.user.is_staff:
        qs = qs.filter(invitees=request.user)
    return render(request, "meetings/list.html", {
        "upcoming": qs.exclude(status=Meeting.Status.ENDED).order_by("scheduled_at"),
        "past": qs.filter(status=Meeting.Status.ENDED)[:30],
    })


@login_required
@user_passes_test(lambda u: u.is_staff)
def meeting_create(request):
    form = MeetingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        meeting = form.save(commit=False)
        meeting.created_by = request.user
        meeting.save()
        form.save_m2m()
        _notify(request, meeting)
        messages.success(request, "Совещание создано, сотрудникам отправлено приглашение.")
        return redirect("meeting_detail", pk=meeting.pk)
    return render(request, "meetings/form.html", {"form": form})


def _notify(request, meeting):
    link = request.build_absolute_uri(reverse("meeting_room", args=[meeting.pk]))
    when = timezone.localtime(meeting.scheduled_at).strftime("%d.%m.%Y %H:%M")
    mails = [
        (f"Обязательное совещание: {meeting.title}",
         f"Вы должны присутствовать онлайн.\nТема: {meeting.title}\nНачало: {when}\nВход: {link}\n"
         "Совещание записывается.",
         settings.DEFAULT_FROM_EMAIL, [u.email])
        for u in meeting.invitees.exclude(email="")
    ]
    if mails:
        send_mass_mail(mails, fail_silently=True)


@login_required
def meeting_detail(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    if not meeting.can_view(request.user):
        return HttpResponseForbidden("Вы не приглашены на это совещание.")
    by_user = {a.user_id: a for a in meeting.attendances.all()}
    roster = [{"user": u, "att": by_user.get(u.pk)} for u in meeting.invitees.order_by("last_name", "first_name", "username")]
    present = sum(1 for r in roster if r["att"] and r["att"].first_joined)
    percent = round(present / len(roster) * 100) if roster else 0
    return render(request, "meetings/detail.html", {
        "meeting": meeting, "roster": roster, "present": present, "percent": percent,
        "absent": len(roster) - present, "can_manage": meeting.can_manage(request.user),
    })


@login_required
def meeting_room(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    if not meeting.invitees.filter(pk=request.user.pk).exists() and not meeting.can_manage(request.user):
        return HttpResponseForbidden("Вы не приглашены на это совещание.")
    if meeting.status == Meeting.Status.ENDED:
        messages.info(request, "Совещание уже завершено.")
        return redirect("meeting_detail", pk=pk)
    return render(request, "meetings/room.html", {
        "meeting": meeting,
        "jitsi_domain": settings.JITSI_DOMAIN,
        "display_name": request.user.get_full_name() or request.user.username,
        "can_manage": meeting.can_manage(request.user),
    })


@login_required
@require_POST
def presence(request, pk, action):
    """join / ping / leave — вызывается из браузера, пока человек в комнате."""
    meeting = get_object_or_404(Meeting, pk=pk)
    if action not in ("join", "ping", "leave"):
        raise Http404
    if meeting.status == Meeting.Status.ENDED:
        return JsonResponse({"ended": True})
    if not meeting.invitees.filter(pk=request.user.pk).exists() and not meeting.can_manage(request.user):
        return HttpResponseForbidden()
    att, _ = Attendance.objects.get_or_create(meeting=meeting, user=request.user)
    att.touch(online=(action != "leave"))
    if meeting.status == Meeting.Status.SCHEDULED and action == "join":
        meeting.status = Meeting.Status.LIVE
        meeting.started_at = timezone.now()
        meeting.save(update_fields=["status", "started_at"])
    return JsonResponse({"ok": True})


@login_required
@require_POST
def meeting_end(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    if not meeting.can_manage(request.user):
        return HttpResponseForbidden()
    for att in meeting.attendances.filter(is_online=True):
        att.touch(online=False)
    rec.begin_processing(meeting.pk)  # если запись ещё не закрыта — закрыть и конвертировать в MP4
    meeting.status = Meeting.Status.ENDED
    meeting.ended_at = timezone.now()
    meeting.save(update_fields=["status", "ended_at"])
    return redirect("meeting_detail", pk=pk)


@csrf_exempt  # авторизация: сессия организатора (+CSRF-заголовок) ИЛИ токен сервера записи
@require_POST
def recording_upload(request, pk):
    """Принимает запись.
    - из браузера организатора: поле `chunk` (+ `index`) — кусочки дописываются в файл;
    - от сервера записи (Jibri): заголовок X-Upload-Token и поле `file` — готовый файл (mp4/webm/mkv).
    После завершения запись автоматически конвертируется в MP4.
    """
    meeting = get_object_or_404(Meeting, pk=pk)
    token = settings.RECORDING_UPLOAD_TOKEN
    by_token = bool(token) and hmac.compare_digest(request.headers.get("X-Upload-Token", ""), token)
    if not by_token:
        if not (request.user.is_authenticated and meeting.can_manage(request.user)):
            return HttpResponseForbidden()
        from django.middleware.csrf import CsrfViewMiddleware
        reason = CsrfViewMiddleware(lambda r: None).process_view(request, None, (), {})
        if reason is not None:
            return reason

    folder = os.path.join(settings.MEDIA_ROOT, "recordings")
    os.makedirs(folder, exist_ok=True)

    if "chunk" in request.FILES:
        rel = f"recordings/{meeting.room_name}.webm"
        first = request.POST.get("index", "0") == "0"
        with open(os.path.join(settings.MEDIA_ROOT, rel), "wb" if first else "ab") as fh:
            for part in request.FILES["chunk"].chunks():
                fh.write(part)
        Meeting.objects.filter(pk=meeting.pk).update(recording=rel, recording_state="recording")
        return JsonResponse({"ok": True})

    if "file" in request.FILES:
        up = request.FILES["file"]
        ext = os.path.splitext(up.name)[1].lower()
        ext = ext if ext in (".mp4", ".webm", ".mkv") else ".mp4"
        rel = f"recordings/{meeting.room_name}{ext}"
        with open(os.path.join(settings.MEDIA_ROOT, rel), "wb") as fh:
            for part in up.chunks():
                fh.write(part)
        Meeting.objects.filter(pk=meeting.pk).update(recording=rel)
        rec.start_for_uploaded_file(meeting.pk)
        return JsonResponse({"ok": True})

    return HttpResponse("Нет файла", status=400)


@login_required
@require_POST
def recording_finish(request, pk):
    """Браузер организатора сообщает: запись остановлена, можно собирать MP4."""
    meeting = get_object_or_404(Meeting, pk=pk)
    if not meeting.can_manage(request.user):
        return HttpResponseForbidden()
    rec.begin_processing(meeting.pk)
    return JsonResponse({"ok": True})


def _ranged_response(request, path, content_type):
    """Отдача файла с поддержкой Range — без неё в плеере не работает перемотка."""
    size = os.path.getsize(path)
    start, end, status = 0, size - 1, 200
    header = request.headers.get("Range", "")
    if header.startswith("bytes="):
        try:
            a, _, b = header[6:].split(",")[0].partition("-")
            if a == "":
                start = max(size - int(b), 0)
            else:
                start = int(a)
                end = min(int(b), size - 1) if b else size - 1
        except ValueError:
            start, end = 0, size - 1
        if start > end or start >= size:
            resp = HttpResponse(status=416)
            resp["Content-Range"] = f"bytes */{size}"
            return resp
        status = 206
    length = end - start + 1

    def stream():
        with open(path, "rb") as fh:
            fh.seek(start)
            left = length
            while left > 0:
                data = fh.read(min(1024 * 512, left))
                if not data:
                    break
                left -= len(data)
                yield data

    resp = StreamingHttpResponse(stream(), status=status, content_type=content_type)
    resp["Content-Length"] = str(length)
    resp["Accept-Ranges"] = "bytes"
    if status == 206:
        resp["Content-Range"] = f"bytes {start}-{end}/{size}"
    return resp


@login_required
def recording_file(request, pk):
    """Отдаёт запись только тем, кто имеет доступ. В продакшене лучше X-Accel-Redirect (nginx)."""
    meeting = get_object_or_404(Meeting, pk=pk)
    if not meeting.can_view(request.user):
        return HttpResponseForbidden()
    if not meeting.recording or not os.path.exists(meeting.recording.path):
        raise Http404("Записи нет")
    ext = meeting.recording_ext
    resp = _ranged_response(request, meeting.recording.path,
                            {"mp4": "video/mp4", "webm": "video/webm", "mkv": "video/x-matroska"}.get(ext, "application/octet-stream"))
    if request.GET.get("download"):
        resp["Content-Disposition"] = f'attachment; filename="{meeting.room_name}.{ext}"'
    return resp
