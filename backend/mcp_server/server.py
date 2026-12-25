from pydantic import AnyHttpUrl

from mcp.server.fastmcp import FastMCP
from mcp.server.auth.settings import AuthSettings
from backend.mcp_server.tools import register_commerce_tools
from backend.mcp_server.recommendation_tools import (
    register_recommendation_tools
)
from mcp.server.auth.middleware.auth_context import (
    get_access_token
)

from backend.mcp_server.auth import TwiggyTokenVerifier


mcp = FastMCP(
    name="Twiggy Genie",
    instructions=(
        "Twiggy Genie provides restaurant discovery, "
        "food recommendations, shopping cart management, "
        "secure ordering and delivery tracking."
    ),
    host="127.0.0.1",
    port=8081,
    stateless_http=True,
    json_response=True,
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl(
            "http://127.0.0.1:8080"
        ),
        resource_server_url=AnyHttpUrl(
            "http://127.0.0.1:8081/mcp"
        ),
        required_scopes=["twiggy:commerce"]
    )
)


@mcp.tool()
def health_check() -> dict:
    """Check authenticated MCP connectivity."""

    access_token = get_access_token()

    if access_token is None:
        raise PermissionError(
            "Authentication required."
        )

    return {
        "service": "Twiggy Genie MCP",
        "status": "healthy",
        "authenticated": True,
        "transport": "streamable-http"
    }

register_commerce_tools(mcp)
register_recommendation_tools(mcp)
if __name__ == "__main__":
    mcp.run(transport="streamable-http")