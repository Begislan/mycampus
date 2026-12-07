"""Превращает запись (webm из браузера, mkv и т.п.) в MP4 (H.264 + AAC, faststart)."""
import logging
import os
import subprocess
import threading

from django.conf import settings
from django.db import connection

log = logging.getLogger(__name__)


def begin_processing(meeting_id):
    """Атомарно перевести recording -> processing и запустить конвертацию. Безопасно вызывать много раз."""
    from .models import Meeting
    changed = Meeting.objects.filter(pk=meeting_id, recording_state="recording").update(recording_state="processing")
    if changed:
        threading.Thread(target=_convert, args=(meeting_id,), daemon=True).start()
    return bool(changed)


def start_for_uploaded_file(meeting_id):
    from .models import Meeting
    Meeting.objects.filter(pk=meeting_id).update(recording_state="processing")
    threading.Thread(target=_convert, args=(meeting_id,), daemon=True).start()


def _convert(meeting_id):
    from .models import Meeting
    try:
        m = Meeting.objects.get(pk=meeting_id)
        src = m.recording.path
        if src.lower().endswith(".mp4"):
            Meeting.objects.filter(pk=meeting_id).update(recording_state="ready")
            return
        dst = os.path.splitext(src)[0] + ".mp4"
        cmd = [settings.FFMPEG_BIN, "-y", "-i", src,
               "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", dst]
        subprocess.run(cmd, check=True, capture_output=True, timeout=60 * 60 * 6)
        rel = os.path.relpath(dst, settings.MEDIA_ROOT).replace(os.sep, "/")
        Meeting.objects.filter(pk=meeting_id).update(recording=rel, recording_state="ready")
        if settings.RECORDING_DELETE_SOURCE:
            try:
                os.remove(src)
            except OSError:
                pass
    except Exception:  # нет ffmpeg, битый файл и т.д.: исходник остаётся доступным
        log.exception("MP4 conversion failed for meeting %s", meeting_id)
        Meeting.objects.filter(pk=meeting_id).update(recording_state="failed")
    finally:
        connection.close()
