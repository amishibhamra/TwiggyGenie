import json
import time

from contextlib import asynccontextmanager

from mcp import ClientSession

from mcp.client.streamable_http import (
    streamablehttp_client
)

from backend.agent.config import MCP_URL


ALLOWED_TOOLS = frozenset({
    "health_check",
    "search_restaurants",
    "get_menu",
    "recommend_food",
    "add_to_cart",
    "view_cart",
    "update_cart_item",
    "remove_cart_item",
    "swap_cart_item",
    "clear_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
    "get_order_history"
})


class MCPToolError(RuntimeError):
    pass


class AgentMCPClient:

    def __init__(
        self,
        token: str,
        url: str = MCP_URL
    ):

        if not token or not token.strip():
            raise ValueError(
                "Authentication token is required."
            )

        self._token = token.strip()
        self.url = url

    @asynccontextmanager
    async def connect(self):

        headers = {
            "Authorization": f"Bearer {self._token}"
        }

        async with streamablehttp_client(
            self.url,
            headers=headers
        ) as streams:

            read_stream, write_stream, _ = streams

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                await session.initialize()

                yield session

    async def list_tools(self) -> list[dict]:

        async with self.connect() as session:

            response = await session.list_tools()

            return [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.inputSchema,
                    "output_schema": tool.outputSchema
                }
                for tool in response.tools
                if tool.name in ALLOWED_TOOLS
            ]

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict | None = None
    ) -> dict:

        if tool_name not in ALLOWED_TOOLS:
            raise MCPToolError(
                f"Tool is not allowed: {tool_name}"
            )

        arguments = arguments or {}

        if not isinstance(arguments, dict):
            raise ValueError(
                "Tool arguments must be a dictionary."
            )

        start = time.perf_counter()

        async with self.connect() as session:

            response = await session.call_tool(
                tool_name,
                arguments=arguments
            )

        elapsed = time.perf_counter() - start

        if response.isError:

            error_messages = [
                item.text
                for item in response.content
                if getattr(item, "type", None) == "text"
            ]

            raise MCPToolError(
                " | ".join(error_messages)
                or "MCP tool execution failed."
            )

        data = self.extract_result(response)

        return {
            "success": True,
            "tool": tool_name,
            "data": data,
            "latency_seconds": round(elapsed, 3)
        }

    @staticmethod
    def extract_result(response):

        structured = getattr(
            response,
            "structuredContent",
            None
        )

        if structured is not None:

            if (
                isinstance(structured, dict)
                and set(structured.keys()) == {"result"}
            ):
                return structured["result"]

            return structured

        results = []

        for item in response.content:

            if getattr(item, "type", None) != "text":
                continue

            try:

                results.append(
                    json.loads(item.text)
                )

            except json.JSONDecodeError:

                results.append(item.text)

        if len(results) == 1:
            return results[0]

        return results