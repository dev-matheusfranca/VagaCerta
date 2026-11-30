import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from billing.api import router
from billing.asaas import AsaasClient, AsaasError, asaas_client
from billing.catalog_client import CatalogClient, catalog_client
from billing.config import (
    ASAAS_API_KEY,
    ASAAS_URL,
    ASAAS_WEBHOOK_TOKEN,
    DATABASE_URL,
    KEYCLOAK_ISSUER,
    KEYCLOAK_JWKS_URL,
)
from vagacerta_auth import TokenVerifier, keycloak_verifier


def create_app(
    database_url: str,
    catalog: CatalogClient,
    asaas: AsaasClient | None,
    tokens: TokenVerifier,
    webhook_token: str,
) -> FastAPI:
    app = FastAPI(title="VagaCerta · Billing")
    app.state.sessionmaker = async_sessionmaker(
        create_async_engine(database_url), expire_on_commit=False
    )
    app.state.catalog = catalog
    app.state.asaas = asaas
    app.state.tokens = tokens
    app.state.webhook_token = webhook_token
    app.include_router(router)

    @app.exception_handler(AsaasError)
    async def payment_refused(request: Request, error: AsaasError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=422)

    @app.exception_handler(httpx.HTTPError)
    async def dependency_unavailable(request: Request, error: httpx.HTTPError) -> JSONResponse:
        return JSONResponse(
            {"detail": "Serviço indisponível no momento, tente de novo"}, status_code=503
        )

    return app


app = create_app(
    DATABASE_URL,
    catalog_client(),
    asaas_client(ASAAS_URL, ASAAS_API_KEY),
    keycloak_verifier(KEYCLOAK_ISSUER, KEYCLOAK_JWKS_URL),
    ASAAS_WEBHOOK_TOKEN,
)
