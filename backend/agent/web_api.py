import asyncio
import hashlib
import json
import time

import httpx

from fastapi import (
    FastAPI,
    Depends,
    HTTPException
)

from fastapi.middleware.cors import CORSMiddleware

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from fastapi.responses import StreamingResponse

from pydantic import BaseModel, Field

from backend.agent.config import COMMERCE_URL
from backend.agent.orchestrator import GenieAgent
from backend.agent.mcp_client import AgentMCPClient


app = FastAPI(
    title="Twiggy Genie Chat API",
    version="1.0.0",
    description="Authenticated conversational food ordering"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"]
)


security = HTTPBearer(auto_error=False)

sessions = {}

SESSION_TTL = 1800
MAX_SESSIONS = 128

# Serialize local inference on the shared CPU model.

execution_lock = asyncio.Lock()


class ChatRequest(BaseModel):

    message: str = Field(
        min_length=1,
        max_length=2000
    )

    session_id: str = Field(
        default="default",
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$"
    )


def public_data(value):

    # Do not expose authentication secrets or
    # internal confirmation IDs in the web response.

    if isinstance(value, dict):

        return {
            key: public_data(item)
            for key, item in value.items()
            if key.lower() not in {
                "token",
                "access_token",
                "confirmation_id",
                "password",
                "password_hash"
            }
        }

    if isinstance(value, list):

        return [
            public_data(item)
            for item in value
        ]

    return value


async def authenticate(
    credentials: HTTPAuthorizationCredentials = Depends(
        security
    )
):

    if credentials is None:

        raise HTTPException(
            status_code=401,
            detail="Authentication required"
        )

    token = credentials.credentials

    try:

        async with httpx.AsyncClient(
            timeout=15
        ) as client:

            response = await client.get(
                f"{COMMERCE_URL}/api/profile/me",
                headers={
                    "Authorization": f"Bearer {token}"
                }
            )

    except httpx.RequestError:

        raise HTTPException(
            status_code=503,
            detail="Commerce service unavailable"
        )

    if response.status_code in (401, 403):

        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token"
        )

    if response.status_code != 200:

        raise HTTPException(
            status_code=503,
            detail="Could not retrieve user profile"
        )

    data = response.json()

    profile = data.get("profile", data)

    diet = profile.get("diet")
    allergens = profile.get("allergens")
    budget = profile.get("budget")

    if (
        diet not in {
            "veg", "jain", "eggetarian", "nonveg"
        }
        or not isinstance(allergens, list)
        or not all(
            isinstance(item, str)
            for item in allergens
        )
        or not isinstance(budget, (int, float))
        or budget <= 0
    ):

        raise HTTPException(
            status_code=422,
            detail="Complete your food profile before chatting"
        )

    return {
        "token": token,
        "diet": diet,
        "allergens": allergens,
        "budget": int(budget)
    }


# Publish tool events as they occur.

class StreamingGenieAgent(GenieAgent):

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.event_queue = None

    async def call(self, tool, arguments=None):

        if self.event_queue is not None:

            await self.event_queue.put({
                "type": "tool_start",
                "tool": tool,
                "arguments": public_data(
                    arguments or {}
                )
            })

        start = time.perf_counter()

        try:

            data = await super().call(
                tool,
                arguments
            )

        except Exception:

            if self.event_queue is not None:

                await self.event_queue.put({
                    "type": "tool_end",
                    "tool": tool,
                    "success": False
                })

            raise

        if self.event_queue is not None:

            event = {
                "type": "tool_end",
                "tool": tool,
                "success": True,
                "latency_seconds": round(
                    time.perf_counter() - start,
                    3
                )
            }

            if tool in {
                "view_cart",
                "add_to_cart",
                "update_cart_item",
                "remove_cart_item",
                "clear_cart"
            }:

                event["cart"] = public_data(data)

            await self.event_queue.put(event)

        return data


def get_session(request, auth):

    now = time.monotonic()

    expired = [
        key for key, value in sessions.items()
        if now - value["last_used"] > SESSION_TTL
    ]

    for key in expired:

        sessions.pop(key, None)

    token_hash = hashlib.sha256(
        auth["token"].encode()
    ).hexdigest()

    key = (
        token_hash,
        request.session_id
    )

    fingerprint = (
        auth["diet"],
        tuple(sorted(auth["allergens"])),
        auth["budget"]
    )

    existing = sessions.get(key)

    if (
        existing
        and existing["fingerprint"] == fingerprint
    ):

        existing["last_used"] = now

        return existing["agent"]

    if len(sessions) >= MAX_SESSIONS:

        oldest = min(
            sessions,
            key=lambda k: sessions[k]["last_used"]
        )

        sessions.pop(oldest, None)

    agent = StreamingGenieAgent(
        token=auth["token"],
        profile_diet=auth["diet"],
        profile_allergens=auth["allergens"],
        profile_budget=auth["budget"]
    )

    sessions[key] = {
        "agent": agent,
        "last_used": now,
        "fingerprint": fingerprint
    }

    return agent


async def execute_chat(
    request,
    auth,
    event_queue=None
):

    async with execution_lock:

        agent = get_session(
            request,
            auth
        )

        agent.event_queue = event_queue

        try:

            result = await agent.chat(
                request.message
            )

            return public_data(result)

        finally:

            agent.event_queue = None


@app.get("/api/chat/health")
async def health():

    return {
        "status": "healthy",
        "service": "twiggy-genie-chat",
        "inference": "local",
        "external_llm_api_calls": 0
    }


@app.post("/api/chat")
async def chat(
    request: ChatRequest,
    auth: dict = Depends(authenticate)
):

    return await execute_chat(
        request,
        auth
    )


def sse(event):

    return (
        "data: "
        + json.dumps(event, default=str)
        + "\n\n"
    )


@app.post("/api/chat/stream")
async def stream_chat(
    request: ChatRequest,
    auth: dict = Depends(authenticate)
):

    async def generate():

        queue = asyncio.Queue()

        async def worker():

            try:

                result = await execute_chat(
                    request,
                    auth,
                    queue
                )

                await queue.put({
                    "type": "response",
                    "result": result
                })

            except Exception:

                await queue.put({
                    "type": "error",
                    "message": "Chat execution failed"
                })

            finally:

                await queue.put({
                    "type": "done"
                })

        task = asyncio.create_task(worker())

        yield sse({
            "type": "start",
            "session_id": request.session_id
        })

        while True:

            try:

                event = await asyncio.wait_for(
                    queue.get(),
                    timeout=10
                )

            except asyncio.TimeoutError:

                yield ": heartbeat\n\n"
                continue

            yield sse(event)

            if event["type"] == "done":

                break

        await task

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@app.get("/api/chat/cart")
async def live_cart(
    auth: dict = Depends(authenticate)
):

    client = AgentMCPClient(
        auth["token"]
    )

    try:

        result = await client.call_tool(
            "view_cart", {}
        )

        if not result["success"]:

            raise HTTPException(
                status_code=502,
                detail="Cart retrieval failed"
            )

        return public_data(
            result["data"]
        )

    except HTTPException:

        raise

    except Exception:

        raise HTTPException(
            status_code=502,
            detail="MCP service unavailable"
        )