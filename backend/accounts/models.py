from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Project-owned identity model from the first migration."""


class Challenge(models.Model):
    sent = models.BooleanField(default=False)
    email = models.EmailField(unique=True)
    digest = models.CharField(max_length=64)
    issued = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
