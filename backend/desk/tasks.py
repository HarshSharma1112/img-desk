from datetime import timedelta

from celery import shared_task
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .collaboration import inbox
from .models import Notification


@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=4)
@transaction.atomic
def deliver(pk):
    row = Notification.objects.select_for_update().get(pk=pk)
    if row.sent or row.suppressed:
        return
    if not row.user.is_active or not inbox(row.user).filter(pk=pk).exists():
        # Suppress future delivery even if the role is later restored.
        row.suppressed = True
        row.save(update_fields=["suppressed"])
        return
    if row.user.email and not send_mail(
        "IMG Desk", f"{row.issue.key} · {row.message}", None, [row.user.email]
    ):
        raise OSError("Mail failed")
    row.sent = True
    row.save(update_fields=["sent"])


@shared_task
def pending():
    from accounts.models import Challenge
    from accounts.tasks import mail_code

    for pk in (
        Challenge.objects.filter(
            sent=False, issued__gte=timezone.now() - timedelta(minutes=10)
        )
        .exclude(digest="")
        .values_list("pk", flat=True)[:100]
    ):
        mail_code.delay(pk)
    for pk in (
        Notification.objects.filter(sent=False, suppressed=False)
        .order_by("updated")
        .values_list("pk", flat=True)[:100]
    ):
        deliver.delay(pk)


@shared_task
def check_incidents():
    from .incidents import cutoff, escalate
    from .models import Incident

    for pk in Incident.objects.filter(
        created__lte=cutoff(), acknowledged=None, resolved=None, escalated=None
    ).values_list("pk", flat=True):
        escalate(pk)


@shared_task
def sync_repo(pk):
    from .repositories import sync

    sync(pk)


@shared_task
def sync_all():
    from .models import Repository

    for pk in Repository.objects.values_list("pk", flat=True):
        sync_repo.delay(pk)
