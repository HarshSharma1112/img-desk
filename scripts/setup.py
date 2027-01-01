"""Create private development settings once."""

import os
import secrets
from pathlib import Path

template = Path(".env.example").read_text()
for name in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD"):
    template = template.replace(f"{name}=\n", f"{name}={secrets.token_urlsafe(48)}\n")
try:
    descriptor = os.open(".env", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
except FileExistsError:
    print("Existing .env preserved")
else:
    with os.fdopen(descriptor, "w") as stream:
        stream.write(template)
