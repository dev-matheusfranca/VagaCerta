import httpx


class KeycloakAdmin:
    """Admin REST API do realm, com o token do cliente de serviço catalog-service."""

    def __init__(self, http: httpx.AsyncClient, token_url: str, client_secret: str) -> None:
        self._http = http
        self._token_form = {
            "grant_type": "client_credentials",
            "client_id": "catalog-service",
            "client_secret": client_secret,
        }
        self._token_url = token_url

    async def add_to_new_group(self, user_id: str, group: str) -> None:
        token = await self._http.post(self._token_url, data=self._token_form)
        token.raise_for_status()
        headers = {"Authorization": f"Bearer {token.json()['access_token']}"}
        created = await self._http.post("/groups", json={"name": group}, headers=headers)
        created.raise_for_status()
        group_id = created.headers["Location"].rsplit("/", 1)[1]
        joined = await self._http.put(f"/users/{user_id}/groups/{group_id}", headers=headers)
        joined.raise_for_status()
