import os

import httpx

from mcp.server.auth.middleware.auth_context import (
    get_access_token
)


COMMERCE_BASE_URL = os.getenv(
    "COMMERCE_BASE_URL",
    "http://127.0.0.1:8080"
).rstrip("/")


class CommerceAPIError(Exception):
    pass


class CommerceClient:

    async def request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        json: dict | None = None
    ):
        access_token = get_access_token()

        if access_token is None:
            raise CommerceAPIError(
                "Authentication required."
            )

        headers = {
            "Authorization": f"Bearer {access_token.token}",
            "Accept": "application/json"
        }

        try:
            async with httpx.AsyncClient(
                base_url=COMMERCE_BASE_URL,
                timeout=15.0,
                follow_redirects=False
            ) as client:

                response = await client.request(
                    method=method,
                    url=path,
                    headers=headers,
                    params=params,
                    json=json
                )

        except httpx.TimeoutException:
            raise CommerceAPIError(
                "Commerce service timed out. "
                "Check the current state before retrying."
            ) from None

        except httpx.RequestError:
            raise CommerceAPIError(
                "Commerce service is unavailable."
            ) from None

        if response.status_code >= 500:
            raise CommerceAPIError(
                "Internal commerce service error."
            )

        try:
            data = response.json()

        except ValueError:
            raise CommerceAPIError(
                "Invalid commerce service response."
            ) from None

        if not response.is_success:

            detail = (
                data.get("detail", "Request failed.")
                if isinstance(data, dict)
                else "Request failed."
            )

            raise CommerceAPIError(
                f"HTTP {response.status_code}: {detail}"
            )

        return data

    async def get(
        self,
        path: str,
        params: dict | None = None
    ):
        return await self.request(
            "GET",
            path,
            params=params
        )

    async def post(
        self,
        path: str,
        data: dict | None = None
    ):
        return await self.request(
            "POST",
            path,
            json=data
        )

    async def patch(
        self,
        path: str,
        data: dict
    ):
        return await self.request(
            "PATCH",
            path,
            json=data
        )

    async def delete(
        self,
        path: str
    ):
        return await self.request(
            "DELETE",
            path
        )


commerce_client = CommerceClient()