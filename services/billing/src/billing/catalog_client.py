import time
from collections.abc import AsyncGenerator
from uuid import UUID

import httpx

from billing.config import CATALOG_URL, CLIENT_ID, CLIENT_SECRET, KEYCLOAK_TOKEN_URL
from vagacerta_http import ResilientTransport


class ClientCredentials(httpx.Auth):
    """Token de serviço do Keycloak (client credentials), reaproveitado até perto de expirar."""

    def __init__(self, token_url: str, client_id: str, client_secret: str) -> None:
        self._token_url = token_url
        self._form = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        }
        self._token = ""
        self._expires_at = 0.0

    async def async_auth_flow(
        self, request: httpx.Request
    ) -> AsyncGenerator[httpx.Request, httpx.Response]:
        if time.monotonic() >= self._expires_at:
            response = yield httpx.Request("POST", self._token_url, data=self._form)
            await response.aread()
            response.raise_for_status()
            token = response.json()
            self._token = token["access_token"]
            self._expires_at = time.monotonic() + token["expires_in"] - 30
        request.headers["Authorization"] = f"Bearer {self._token}"
        yield request


class CatalogClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def professional_count(self, business_id: UUID) -> int:
        response = await self._http.get(f"/businesses/{business_id}")
        response.raise_for_status()
        return len(response.json()["professionals"])

    async def set_active(self, business_id: UUID, active: bool) -> None:
        response = await self._http.put(
            f"/businesses/{business_id}/active", json={"active": active}
        )
        response.raise_for_status()


def catalog_client() -> CatalogClient:
    auth = ClientCredentials(KEYCLOAK_TOKEN_URL, CLIENT_ID, CLIENT_SECRET)
    return CatalogClient(
        httpx.AsyncClient(
            base_url=CATALOG_URL, timeout=2, auth=auth, transport=ResilientTransport()
        )
    )
