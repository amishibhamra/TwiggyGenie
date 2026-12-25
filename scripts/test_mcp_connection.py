import asyncio
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


COMMERCE_URL = "http://127.0.0.1:8080"
MCP_URL = "http://127.0.0.1:8081/mcp"


async def main():
    print("Generating evaluation token...")

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{COMMERCE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Delhi",
                "budget": 300
            }
        )

        response.raise_for_status()
        token = response.json()["token"]

    print("Evaluation token generated.")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    print("Connecting to authenticated MCP server...")

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:
            await session.initialize()

            print("Authenticated connection successful.")

            tools = await session.list_tools()

            print("\nAvailable tools:")

            for tool in tools.tools:
                print(f"- {tool.name}")

            result = await session.call_tool(
                "health_check",
                arguments={}
            )

            print("\nTool response:")
            print(result.model_dump_json(indent=2))

            if result.isError:
                raise RuntimeError("Health check failed.")

            print("\nAuthenticated MCP test passed.")


if __name__ == "__main__":
    asyncio.run(main())