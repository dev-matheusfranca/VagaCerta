import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+asyncpg://vagacerta@localhost:5440/billing"
)
CATALOG_URL = os.environ.get("CATALOG_URL", "http://localhost:8001")
KEYCLOAK_ISSUER = os.environ.get("KEYCLOAK_ISSUER", "http://localhost:8080/auth/realms/vagacerta")
KEYCLOAK_JWKS_URL = os.environ.get(
    "KEYCLOAK_JWKS_URL", f"{KEYCLOAK_ISSUER}/protocol/openid-connect/certs"
)
KEYCLOAK_TOKEN_URL = os.environ.get(
    "KEYCLOAK_TOKEN_URL", f"{KEYCLOAK_ISSUER}/protocol/openid-connect/token"
)
CLIENT_ID = os.environ.get("CLIENT_ID", "billing-service")
CLIENT_SECRET = os.environ.get("CLIENT_SECRET", "billing-dev-secret")
ASAAS_URL = os.environ.get("ASAAS_URL", "https://api-sandbox.asaas.com/v3")
ASAAS_API_KEY = os.environ.get("ASAAS_API_KEY", "")
ASAAS_WEBHOOK_TOKEN = os.environ.get("ASAAS_WEBHOOK_TOKEN", "")
CHECK_SECONDS = int(os.environ.get("CHECK_SECONDS", "60"))
