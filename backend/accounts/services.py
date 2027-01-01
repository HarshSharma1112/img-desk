import secrets
from datetime import timedelta

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import Challenge, User


def digest(email, code):
    return salted_hmac("desk-otp", email + "|" + code, algorithm="sha256").hexdigest()


def request_code(email):
    code = f"{secrets.randbelow(1000000):06d}"
    now = timezone.now()
    with transaction.atomic():
        challenge, new = Challenge.objects.select_for_update().get_or_create(
            email=email, defaults={"issued": now}
        )
        if not new and challenge.issued > now - timedelta(minutes=1):
            return
        if User.objects.filter(username=email).exists():
            return
        challenge.digest = digest(email, code)
        challenge.issued = now
        challenge.attempts = 0
        challenge.save()
    send_mail("IMG Desk verification", code, None, [email])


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
