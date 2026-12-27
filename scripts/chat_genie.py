import asyncio
import httpx

from backend.agent.config import COMMERCE_URL
from backend.agent.orchestrator import GenieAgent


async def main():

    async with httpx.AsyncClient(timeout=15) as client:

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

    agent = GenieAgent(
        token=token,
        profile_diet="veg",
        profile_allergens=["peanut"],
        profile_budget=500
    )

    print("\nWelcome to Twiggy Genie!")
    print("Type exit to quit.\n")

    while True:

        message = input("You: ").strip()

        if message.lower() in ("exit", "quit"):
            break

        if not message:
            continue

        result = await agent.chat(message)

        print("\nGenie:", result["response"])

        for entry in result["tool_trace"]:

            if entry["stage"] == "mcp_execution":
                print("Tool:", entry["tool"])

        print(
            "Time:",
            result["latency_seconds"],
            "seconds\n"
        )


if __name__ == "__main__":
    asyncio.run(main())