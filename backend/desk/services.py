from django.db import transaction

from .models import App, Issue


@transaction.atomic
def _allocate(app_id: int, **fields) -> Issue:
    app = App.objects.select_for_update().get(pk=app_id)
    app.counter += 1
    app.save(update_fields=["counter"])
    return Issue.objects.create(app=app, number=app.counter, **fields)
