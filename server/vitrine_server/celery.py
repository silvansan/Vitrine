import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "vitrine_server.settings")

app = Celery("vitrine_server")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.autodiscover_tasks(["guestmedia"], related_name="backup")
app.autodiscover_tasks(["guestmedia"], related_name="telegram")
app.autodiscover_tasks(["guestmedia"], related_name="diskusage")


@app.on_after_finalize.connect
def setup_schedule(sender, **kwargs):
    # Times of the backup and the "ready for tomorrow?" check are settings staff can change
    # in /manage/settings/, so these run every few minutes and start the job when it is due.
    sender.conf.beat_schedule = {
        "purge-trash-daily": {"task": "guestmedia.tasks.purge_trash", "schedule": crontab(hour=3, minute=17)},
        # Files of past events to the trash, if Settings → Storage asks for it (before the purge).
        "cleanup-old-events": {"task": "guestmedia.tasks.cleanup_old_events", "schedule": crontab(hour=2, minute=47)},
        "uploads-waiting": {"task": "guestmedia.tasks.check_pending_uploads", "schedule": 120.0},
        "vmix-pcs-offline": {"task": "guestmedia.tasks.check_agents", "schedule": 120.0},
        "files-ready-for-tomorrow": {"task": "guestmedia.tasks.check_sync_due", "schedule": 300.0},
        "backup": {"task": "guestmedia.backup.check_backup_due", "schedule": 300.0},
        "morning-summary": {"task": "guestmedia.tasks.check_summary_due", "schedule": 300.0},
        # Thumbnails made the old way are made again, a few every 2 minutes.
        "refresh-thumbnails": {"task": "guestmedia.tasks.refresh_thumbnails", "schedule": 120.0},
        # Approve / Reject buttons in Telegram: read the presses (no public webhook needed).
        "telegram-buttons": {"task": "guestmedia.telegram.poll_updates", "schedule": 3.0},
        "disk-space": {"task": "guestmedia.diskusage.check_disk_space", "schedule": 1800.0},
    }
