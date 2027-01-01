import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def verify() -> None:
    async with streamable_http_client("http://127.0.0.1:8011/probe/mcp") as (rx, tx, _):
        async with ClientSession(rx, tx) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert [tool.name for tool in tools.tools] == ["sample"]
            result = await session.call_tool("sample", {})
            assert not result.isError and result.content[0].text == "synthetic-ready"
            print("Initialized, discovered sample, received synthetic-ready.")


if __name__ == "__main__":
    asyncio.run(verify())
