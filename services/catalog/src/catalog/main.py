import os

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from catalog.api import router
from catalog.keycloak import KeycloakAdmin
from vagacerta_auth import TokenVerifier, keycloak_verifier

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+asyncpg://vagacerta@localhost:5433/catalog"
)
KEYCLOAK_ISSUER = os.environ.get("KEYCLOAK_ISSUER", "http://localhost:8080/auth/realms/vagacerta")
KEYCLOAK_JWKS_URL = os.environ.get(
    "KEYCLOAK_JWKS_URL", f"{KEYCLOAK_ISSUER}/protocol/openid-connect/certs"
)
KEYCLOAK_TOKEN_URL = os.environ.get(
    "KEYCLOAK_TOKEN_URL", f"{KEYCLOAK_ISSUER}/protocol/openid-connect/token"
)
KEYCLOAK_ADMIN_URL = os.environ.get(
    "KEYCLOAK_ADMIN_URL", "http://localhost:8080/auth/admin/realms/vagacerta"
)
CLIENT_SECRET = os.environ.get("CLIENT_SECRET", "catalog-dev-secret")


def create_app(database_url: str, tokens: TokenVerifier, keycloak: KeycloakAdmin) -> FastAPI:
    app = FastAPI(title="VagaCerta · Catalog")
    app.state.sessionmaker = async_sessionmaker(
        create_async_engine(database_url), expire_on_commit=False
    )
    app.state.tokens = tokens
    app.state.keycloak = keycloak
    app.include_router(router)

    @app.exception_handler(httpx.HTTPError)
    async def dependency_unavailable(request: Request, error: httpx.HTTPError) -> JSONResponse:
        return JSONResponse(
            {"detail": "Serviço indisponível no momento, tente de novo"}, status_code=503
        )

    return app


app = create_app(
    DATABASE_URL,
    keycloak_verifier(KEYCLOAK_ISSUER, KEYCLOAK_JWKS_URL),
    KeycloakAdmin(
        httpx.AsyncClient(base_url=KEYCLOAK_ADMIN_URL, timeout=5), KEYCLOAK_TOKEN_URL, CLIENT_SECRET
    ),
)
