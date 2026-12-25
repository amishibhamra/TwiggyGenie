import asyncio
import json
import httpx

from pathlib import Path

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamablehttp_client
)


COMMERCE_URL = "http://127.0.0.1:8080"
MCP_URL = "http://127.0.0.1:8081/mcp"

REQUIRED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order"
}


async def main():

    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"{COMMERCE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Delhi",
                "budget": 500
            }
        )

        response.raise_for_status()
        token = response.json()["token"]

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            result = await session.list_tools()

            tools = {
                tool.name: tool
                for tool in result.tools
            }

            missing = REQUIRED_TOOLS - set(tools)

            assert not missing, (
                f"Missing mandatory tools: {missing}"
            )

            print("All mandatory tools registered.")

            report = []

            for name, tool in tools.items():

                input_schema = tool.inputSchema
                output_schema = tool.outputSchema

                assert input_schema is not None

                if name != "health_check":

                    assert output_schema is not None, (
                        f"{name} has no output schema"
                    )

                report.append({
                    "name": name,
                    "description": tool.description,
                    "input_schema": input_schema,
                    "output_schema": output_schema
                })

                print(
                    name,
                    "| Input:",
                    "PASS",
                    "| Output:",
                    "PASS" if output_schema
                    else "Generic health response"
                )

            output_path = Path(
                "benchmarks/mcp_schema_report.json"
            )

            output_path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            output_path.write_text(
                json.dumps(
                    report,
                    indent=2
                ),
                encoding="utf-8"
            )

            print("\nTotal tools:", len(tools))

            print(
                "Schema report saved:",
                output_path
            )

            print(
                "\nMCP schema verification passed."
            )


if __name__ == "__main__":
    asyncio.run(main())