from asgiref.sync import async_to_sync
from channels.generic.websocket import JsonWebsocketConsumer
from django.contrib.sessions.backends.db import SessionStore

from .models import AppMembership, Issue
from .policy import TEAM


class Live(JsonWebsocketConsumer):
    def connect(self):
        self.user = self.scope["user"]
        self.group = None
        kwargs = self.scope["url_route"]["kwargs"]
        self.app = kwargs.get("app")
        self.number = kwargs.get("number")
        if not self.user.is_authenticated:
            return self.close()
        self.group = f"user.{self.user.pk}"
        if self.app is not None:
            member = AppMembership.objects.filter(
                user=self.user, app_id=self.app
            ).first()
            if not member:
                return self.close()
            if self.number is None:
                if member.role == "reporter":
                    return self.close()
                self.group = f"app.{self.app}"
            else:
                item = Issue.objects.filter(app_id=self.app, number=self.number).first()
                if not item or (
                    member.role == "reporter" and item.reporter_id != self.user.pk
                ):
                    return self.close()
                self.group = f"issue.{item.pk}"
        async_to_sync(self.channel_layer.group_add)(self.group, self.channel_name)
        self.accept()

    def desk_event(self, event):
        issue = Issue.objects.select_related("app").filter(pk=event["issue"]).first()
        if not issue:
            return
        session = SessionStore(self.scope["session"].session_key)
        member = AppMembership.objects.filter(
            app_id=issue.app_id, user=self.user, user__is_active=True
        ).first()
        if not member or session.get("_auth_user_id") != str(self.user.pk):
            return self.close()
        if member.role == "reporter" and (
            issue.reporter_id != self.user.pk or self.group.startswith("app.")
        ):
            return self.close()
        if event["internal"] and member.role not in TEAM:
            return
        self.send_json({"kind": event["kind"], "key": issue.key})

    def disconnect(self, code):
        if self.group:
            async_to_sync(self.channel_layer.group_discard)(
                self.group, self.channel_name
            )
