from pathlib import Path

import httpx

from fastapi import FastAPI, Request
from fastapi.responses import (
    JSONResponse,
    StreamingResponse
)
from fastapi.staticfiles import StaticFiles


ROOT = Path(__file__).resolve().parents[1]

FRONTEND = ROOT / "frontend" / "dist"

COMMERCE = "http://127.0.0.1:8080"
MCP = "http://127.0.0.1:8081"
GENIE = "http://127.0.0.1:8082"


app = FastAPI(
    title="Twiggy Genie Gateway",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)


HOP_HEADERS = {
    "host",
    "connection",
    "keep-alive",
    "transfer-encoding",
    "upgrade",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer"
}


async def proxy(request, upstream, path):

    body = await request.body()

    if len(body) > 1_000_000:

        return JSONResponse(
            {"detail": "Request too large"},
            status_code=413
        )

    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in (
            HOP_HEADERS | {"content-length"}
        )
    }

    url = upstream + path

    if request.url.query:
        url += "?" + request.url.query

    client = httpx.AsyncClient(
        timeout=httpx.Timeout(
            120.0,
            read=None
        ),
        trust_env=False,
        follow_redirects=False
    )

    try:

        outgoing = client.build_request(
            request.method,
            url,
            headers=headers,
            content=body
        )

        response = await client.send(
            outgoing,
            stream=True
        )

    except httpx.HTTPError:

        await client.aclose()

        return JSONResponse(
            {"detail": "Upstream service unavailable"},
            status_code=502
        )

    response_headers = {
        key: value
        for key, value in response.headers.items()
        if key.lower() not in HOP_HEADERS
    }

    async def stream():

        try:

            async for chunk in response.aiter_raw():
                yield chunk

        finally:

            await response.aclose()
            await client.aclose()

    return StreamingResponse(
        stream(),
        status_code=response.status_code,
        headers=response_headers
    )


@app.get("/health")
async def health():

    return {
        "status": "healthy",
        "service": "twiggy-genie-gateway"
    }


@app.api_route(
    "/mcp",
    methods=["GET", "POST", "DELETE", "OPTIONS"]
)
async def mcp_endpoint(request: Request):

    return await proxy(
        request, MCP, "/mcp"
    )


@app.api_route(
    "/api/{path:path}",
    methods=[
        "GET", "POST", "PUT",
        "PATCH", "DELETE",
        "OPTIONS", "HEAD"
    ]
)
async def api_endpoint(
    request: Request,
    path: str
):

    upstream = (
        GENIE
        if path == "chat"
        or path.startswith("chat/")
        else COMMERCE
    )

    return await proxy(
        request,
        upstream,
        "/api/" + path
    )


app.mount(
    "/",
    StaticFiles(
        directory=str(FRONTEND),
        html=True
    ),
    name="frontend"
)