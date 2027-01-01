import base64
import json
import re

import httpx
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .knowledge import store
from .models import Repository
from .services import require


def address(url):
    match = re.fullmatch(
        r"https://github\.com/([A-Za-z0-9_-]{1,80})/([A-Za-z0-9_-][A-Za-z0-9_.-]{0,99})",
        url if isinstance(url, str) else "",
    )
    require(match)
    return "https://api.github.com/repos/" + match[1] + "/" + match[2] + "/git/"


def read(url):
    with httpx.stream(
        "GET", url, follow_redirects=False, trust_env=False, timeout=8
    ) as response:
        response.raise_for_status()
        raw = bytearray()
        for chunk in response.iter_bytes():
            raw.extend(chunk)
            require(len(raw) <= 2000000)
        return json.loads(raw)


def fetch(url):
    root = address(url)
    tree = read(root + "trees/HEAD?recursive=1")
    require(tree.get("truncated") is False)
    snapshot = {}
    for node in tree["tree"]:
        if node["mode"] not in ("100644", "100755") or not node[
            "path"
        ].lower().endswith(".md"):
            continue
        require(
            len(snapshot) < 40
            and node["size"] <= 256000
            and re.fullmatch("[0-9a-f]{40}", node["sha"])
        )
        blob = read(root + "blobs/" + node["sha"])
        snapshot[node["path"]] = base64.b64decode(blob["content"]).decode()
    return snapshot


def sync(pk):
    repo = Repository.objects.get(pk=pk)
    try:
        snapshot = fetch(repo.url)
        with transaction.atomic():
            locked = Repository.objects.select_for_update().get(pk=pk)
            if locked.synced != repo.synced:
                return
            for path, body in snapshot.items():
                store(repo.app_id, path, body, repo)
            locked.document_set.exclude(path__in=snapshot).delete()
            locked.synced = timezone.now()
            locked.error = ""
            locked.save()
    except (
        ValidationError,
        httpx.HTTPError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ) as error:
        Repository.objects.filter(pk=pk, synced=repo.synced).update(
            error=type(error).__name__
        )
        return False
    return True
