from datetime import timedelta

from celery import shared_task
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import Challenge
from .services import otp


@shared_task(autoretry_for=(OSError,), retry_backoff=True)
@transaction.atomic
def mail_code(pk):
    row = Challenge.objects.select_for_update().get(pk=pk)
    if (
        row.sent
        or not row.digest
        or timezone.now() - row.issued > timedelta(minutes=10)
    ):
        return
    if not send_mail(
        "IMG Desk verification", otp(row.email, row.issued), None, [row.email]
    ):
        raise OSError("Mail failed")
    row.sent = True
    row.save(update_fields=["sent"])
