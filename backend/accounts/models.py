from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Project-owned identity model from the first migration."""
