import asyncio
import socket
import threading
import time
from datetime import timedelta

import httpx
import pytest
import uvicorn
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from config.asgi import application
from desk.models import App, AppMembership, Token
from desk.tokens import issue_token


@pytest.mark.django_db(transaction=True)
def test_protocol(client):
    call_command("seed_mcp")
    app = App.objects.get(prefix="CHK")
    user = app.appmembership_set.get().user
    client.force_login(user)
    token = client.post(
        "/api/tokens/",
        {"name": "test", "days": 1, "scopes": ["read", "write"]},
        content_type="application/json",
    ).json()
    raw = token["token"]
    assert raw not in client.get("/api/tokens/").content.decode()
    readonly = issue_token(user, "read", ["read"], 1)[1]
    reporter = get_user_model().objects.create_user(username="outside")
    AppMembership.objects.create(user=reporter, app=app, role="reporter")
    reader = issue_token(reporter, "reporter", ["read"], 1)[1]
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    url = f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
    server = uvicorn.Server(
        uvicorn.Config(application, log_level="warning", access_log=False)
    )
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    thread.start()

    async def exercise(secret, mode):
        async with (
            httpx.AsyncClient(
                headers={"Authorization": "Bearer " + secret}, trust_env=False
            ) as http,
            streamable_http_client(url, http_client=http) as (rx, tx, _),
            ClientSession(rx, tx) as session,
        ):
            await session.initialize()
            tools = await session.list_tools()
            assert len(tools.tools) == 9

            async def call(name, **args):
                result = await session.call_tool(name, args)
                assert not result.isError, result.content
                return result.structuredContent

            issue = {"issue_id": "CHK-142"}
            if mode == "reporter":
                assert "error" in await call("get_issue", **issue)
                return
            if mode == "read":
                assert "error" in await call("add_comment", **issue, body="forbidden")
                return
            assert (await call("list_apps"))["result"]
            assert (await call("list_issues", app=app.pk, status="in_progress"))[
                "result"
            ]["count"] == 1
            assert "error" in await call("list_issues", app=app.pk + 1)
            assert (await call("my_issues"))["result"]
            assert (await call("get_issue", **issue))["result"][
                "status"
            ] == "in_progress"
            assert (await call("search_workbooks", query="upstream"))["result"]
            assert (await call("search_docs", query="deployment", app=app.pk))["result"]
            assert (await call("add_comment", **issue, body="Synthetic investigation"))[
                "result"
            ]
            assert (
                await call("update_issue", **issue, fields={"status": "in_review"})
            )["result"]["status"] == "in_review"
            assert (
                await call("draft_workbook", **issue, fields={"summary": "Review"})
            )["result"]
            assert (await session.get_prompt("fix_issue", issue)).messages
            assert (await session.call_tool("get_issue", {})).isError

    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started
        assert httpx.post(url).status_code == 401
        asyncio.run(exercise(raw, "all"))
        asyncio.run(exercise(readonly, "read"))
        asyncio.run(exercise(reader, "reporter"))
        item = app.issue_set.get(number=142)
        assert item.comment_set.get().internal and item.workbook.summary == "Review"
        assert (
            client.get(f"/api/apps/{app.pk}/issues/142/").json()["status"]
            == "in_review"
        )
        assert (
            client.delete(
                "/api/tokens/", {"id": token["id"]}, content_type="application/json"
            ).status_code
            == 204
        )
        assert (
            httpx.post(url, headers={"Authorization": "Bearer " + raw}).status_code
            == 401
        )
        Token.objects.update(expires=timezone.now() - timedelta(seconds=1))
        assert (
            httpx.post(url, headers={"Authorization": "Bearer " + readonly}).status_code
            == 401
        )
    finally:
        server.should_exit = True
        thread.join(10)
