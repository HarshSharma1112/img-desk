import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import Challenge, User


def digest(email, code):
    return salted_hmac("desk-otp", email + "|" + code, algorithm="sha256").hexdigest()


def request_code(email):
    now = timezone.now()
    with transaction.atomic():
        challenge, new = Challenge.objects.select_for_update().get_or_create(
            email=email, defaults={"issued": now}
        )
        if not new and challenge.issued > now - timedelta(minutes=1):
            return
        if User.objects.filter(username=email).exists():
            return
        code = otp(email, now)
        challenge.sent = False
        challenge.digest = digest(email, code)
        challenge.issued = now
        challenge.attempts = 0
        challenge.save()
    from .tasks import mail_code

    if settings.EMAIL_BACKEND.endswith("locmem.EmailBackend"):
        mail_code(challenge.pk)
    else:
        transaction.on_commit(lambda: mail_code.delay(challenge.pk), robust=True)


@transaction.atomic
def verify(email, code, password):
    row = Challenge.objects.select_for_update().filter(email=email).first()
    if (
        not row
        or not row.digest
        or row.attempts >= 5
        or row.issued < timezone.now() - timedelta(minutes=10)
    ):
        return None
    row.attempts += 1
    row.save()
    if not secrets.compare_digest(row.digest, digest(email, code)):
        return None
    user = User(username=email, email=email)
    validate_password(password, user)
    user.set_password(password)
    user.save()
    row.digest = ""
    row.save()
    return user


def signin(request, email, password):
    return authenticate(request, username=email, password=password)


def otp(email, issued):
    value = int(
        salted_hmac(
            "desk-delivery", email + issued.isoformat(), algorithm="sha256"
        ).hexdigest(),
        16,
    )
    return f"{value % 1000000:06d}"
