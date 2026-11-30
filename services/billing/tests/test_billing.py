import json
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from billing.activation import next_month, sync_activation
from billing.asaas import AsaasClient
from billing.catalog_client import CatalogClient, ClientCredentials
from billing.main import create_app
from vagacerta_auth import AUDIENCE, TokenVerifier

ISSUER = "http://keycloak.test/realms/vagacerta"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
BUSINESS = uuid4()
URL = f"/businesses/{BUSINESS}/subscription"
WEBHOOK_TOKEN = "webhook-secret"
INVOICE = "https://sandbox.asaas.com/i/abc123"


def token(*roles: str, businesses: tuple[str, ...] = (str(BUSINESS),)) -> dict[str, str]:
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "exp": datetime.now(UTC) + timedelta(minutes=5),
        "realm_access": {"roles": list(roles)},
        "businesses": list(businesses),
        "name": "Rafael Costa",
        "email": "dono@example.com",
    }
    return {"Authorization": f"Bearer {jwt.encode(claims, KEY, algorithm='RS256')}"}


class FakeCatalog:
    def __init__(self):
        self.professionals = 1
        self.calls = []

    async def professional_count(self, business_id):
        return self.professionals

    async def set_active(self, business_id, active):
        self.calls.append((business_id, active))


class FakeAsaas:
    """Responde como a API v3 do Asaas e guarda o que recebeu."""

    def __init__(self):
        self.requests = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        self.requests.append((request.method, request.url.path, body))
        assert request.headers["access_token"] == "sandbox-key"
        if request.url.path == "/v3/customers":
            if body["cpfCnpj"] == "00000000000":
                return httpx.Response(
                    400, json={"errors": [{"code": "invalid", "description": "CPF inválido"}]}
                )
            return httpx.Response(200, json={"id": "cus_1"})
        if request.url.path == "/v3/subscriptions":
            return httpx.Response(200, json={"id": "sub_1"})
        if request.url.path == "/v3/subscriptions/sub_1/payments":
            return httpx.Response(200, json={"data": [{"id": "pay_1", "invoiceUrl": INVOICE}]})
        return httpx.Response(200, json={"id": "sub_1", "deleted": request.method == "DELETE"})


@pytest.fixture(scope="module")
def catalog():
    return FakeCatalog()


@pytest.fixture(scope="module")
def asaas():
    return FakeAsaas()


@pytest.fixture(scope="module")
def app(database_url, catalog, asaas):
    http = httpx.AsyncClient(
        base_url="https://api-sandbox.asaas.com/v3",
        headers={"access_token": "sandbox-key"},
        transport=httpx.MockTransport(asaas.handle),
    )
    return create_app(
        database_url,
        catalog,
        AsaasClient(http),
        TokenVerifier(ISSUER, lambda _: KEY.public_key()),
        WEBHOOK_TOKEN,
    )


@pytest.fixture
async def client(app, catalog, asaas):
    catalog.professionals = 1
    catalog.calls.clear()
    asaas.requests.clear()
    async with AsyncClient(
        transport=ASGITransport(app), base_url="http://test", headers=token("owner")
    ) as client:
        yield client
    async with app.state.sessionmaker() as session:
        await session.execute(text("TRUNCATE subscriptions, processed_events"))
        await session.commit()


async def subscribe(client, plan="solo", cpf="12345678909"):
    return await client.post(
        f"{URL}/checkout", json={"plan": plan, "billing_type": "PIX", "cpf_cnpj": cpf}
    )


async def notify(client, event, event_id=None, due_date="2026-12-01", token=WEBHOOK_TOKEN):
    return await client.post(
        "/asaas/webhook",
        headers={"asaas-access-token": token},
        json={
            "id": event_id or f"evt_{uuid4().hex}",
            "event": event,
            "payment": {
                "id": "pay_1",
                "subscription": "sub_1",
                "dueDate": due_date,
                "invoiceUrl": INVOICE,
            },
        },
    )


async def sync(app, catalog, days=0):
    async with app.state.sessionmaker() as session:
        await sync_activation(session, catalog, datetime.now(UTC) + timedelta(days=days))
    return catalog.calls


async def test_first_visit_starts_a_14_day_trial(client):
    first = await client.get(URL)
    second = await client.get(URL)

    body = first.json()
    trial_ends_at = datetime.fromisoformat(body["trial_ends_at"])
    assert (body["status"], body["payment_url"]) == ("trialing", None)
    assert timedelta(days=13, hours=23) < trial_ends_at - datetime.now(UTC) <= timedelta(days=14)
    assert second.json()["trial_ends_at"] == body["trial_ends_at"]
    assert [(p["id"], p["price_cents"], p["max_professionals"]) for p in body["plans"]] == [
        ("solo", 4900, 1),
        ("equipe", 9900, 5),
    ]


async def test_only_the_owner_of_the_business_sees_the_subscription(client):
    anonymous = await client.get(URL, headers={"Authorization": ""})
    stranger = await client.get(URL, headers=token("owner", businesses=(str(uuid4()),)))
    not_owner = await client.get(URL, headers=token("admin"))

    assert (anonymous.status_code, stranger.status_code, not_owner.status_code) == (401, 403, 403)


async def test_checkout_creates_the_asaas_subscription_and_returns_the_payment_link(client, asaas):
    trial_ends_at = datetime.fromisoformat((await client.get(URL)).json()["trial_ends_at"])

    response = await subscribe(client)
    again = await subscribe(client)

    assert response.status_code == 200
    assert (response.json()["plan"], response.json()["payment_url"]) == ("solo", INVOICE)
    assert again.status_code == 409
    customer, subscription, payments = asaas.requests
    assert customer[:2] == ("POST", "/v3/customers")
    assert customer[2]["cpfCnpj"] == "12345678909"
    assert customer[2]["name"] == "Rafael Costa"
    assert subscription[:2] == ("POST", "/v3/subscriptions")
    assert subscription[2] == {
        "customer": "cus_1",
        "billingType": "PIX",
        "value": 49.0,
        "nextDueDate": trial_ends_at.date().isoformat(),
        "cycle": "MONTHLY",
        "description": "VagaCerta Solo",
        "externalReference": str(BUSINESS),
    }
    assert payments[:2] == ("GET", "/v3/subscriptions/sub_1/payments")


async def test_checkout_without_asaas_key_is_unavailable(app, client):
    asaas, app.state.asaas = app.state.asaas, None
    try:
        response = await subscribe(client)
    finally:
        app.state.asaas = asaas

    assert response.status_code == 503
    assert "ASAAS_API_KEY" in response.json()["detail"]


async def test_checkout_reports_data_refused_by_asaas(client):
    response = await subscribe(client, cpf="00000000000")

    assert (response.status_code, response.json()["detail"]) == (422, "CPF inválido")


async def test_plan_must_fit_the_number_of_professionals(client, catalog):
    catalog.professionals = 3

    solo = await subscribe(client, plan="solo")
    team = await subscribe(client, plan="equipe")

    assert (solo.status_code, team.status_code) == (409, 200)


async def test_changing_plan_updates_the_asaas_value(client, asaas):
    await subscribe(client, plan="solo")

    response = await client.put(f"{URL}/plan", json={"plan": "equipe"})

    assert response.json()["plan"] == "equipe"
    assert asaas.requests[-1] == (
        "PUT",
        "/v3/subscriptions/sub_1",
        {"value": 99.0, "description": "VagaCerta Equipe", "updatePendingPayments": True},
    )


async def test_cancel_removes_the_asaas_subscription(client, asaas):
    await subscribe(client)

    response = await client.post(f"{URL}/cancel")
    again = await client.post(f"{URL}/cancel")

    assert (response.json()["status"], response.json()["payment_url"]) == ("canceled", None)
    assert asaas.requests[-1][:2] == ("DELETE", "/v3/subscriptions/sub_1")
    assert again.status_code == 409


async def test_webhook_rejects_a_wrong_or_missing_token(client):
    await subscribe(client)

    wrong = await notify(client, "PAYMENT_CONFIRMED", token="wrong")
    missing = await client.post(
        "/asaas/webhook", json={"id": "evt_1", "event": "PAYMENT_CONFIRMED"}
    )

    assert (wrong.status_code, missing.status_code) == (401, 401)
    assert (await client.get(URL)).json()["status"] == "trialing"


async def test_payment_events_move_the_status(client):
    await subscribe(client)

    await notify(client, "PAYMENT_CONFIRMED", due_date="2026-12-14")
    active = (await client.get(URL)).json()
    await notify(client, "PAYMENT_OVERDUE", due_date="2027-01-14")
    overdue = (await client.get(URL)).json()
    await notify(client, "PAYMENT_RECEIVED", due_date="2027-01-14")

    assert (active["status"], active["next_due_date"], active["payment_url"]) == (
        "active",
        "2027-01-14",
        None,
    )
    assert (overdue["status"], overdue["next_due_date"], overdue["payment_url"]) == (
        "past_due",
        "2027-01-14",
        INVOICE,
    )
    assert (await client.get(URL)).json()["status"] == "active"


async def test_repeated_event_is_applied_once(client):
    await subscribe(client)

    first = await notify(client, "PAYMENT_OVERDUE", event_id="evt_overdue")
    await notify(client, "PAYMENT_CONFIRMED")
    repeated = await notify(client, "PAYMENT_OVERDUE", event_id="evt_overdue")

    assert (first.status_code, repeated.status_code) == (200, 200)
    assert (await client.get(URL)).json()["status"] == "active"


async def test_events_of_unknown_subscriptions_are_ignored(client):
    response = await notify(client, "PAYMENT_CONFIRMED")

    assert response.status_code == 200


async def test_expired_trial_deactivates_and_payment_reactivates(app, client, catalog):
    await client.get(URL)

    assert await sync(app, catalog, days=13) == []
    assert await sync(app, catalog, days=15) == [(BUSINESS, False)]
    assert (await client.get(URL)).json()["status"] == "expired"

    await subscribe(client)
    await notify(client, "PAYMENT_CONFIRMED")

    assert await sync(app, catalog, days=15) == [(BUSINESS, False), (BUSINESS, True)]


async def test_overdue_business_stays_up_during_the_grace_period(app, client, catalog):
    await subscribe(client)
    due = datetime.now(UTC).date()
    await notify(client, "PAYMENT_OVERDUE", due_date=due.isoformat())

    assert await sync(app, catalog, days=3) == []
    assert await sync(app, catalog, days=4) == [(BUSINESS, False)]


async def test_cancelled_business_stays_up_until_the_paid_month_ends(app, client, catalog):
    await subscribe(client)
    await notify(client, "PAYMENT_CONFIRMED", due_date=datetime.now(UTC).date().isoformat())
    await client.post(f"{URL}/cancel")

    assert await sync(app, catalog, days=27) == []
    assert await sync(app, catalog, days=32) == [(BUSINESS, False)]


def test_next_month_keeps_the_day_when_it_exists():
    assert next_month(date(2026, 1, 31)) == date(2026, 2, 28)
    assert next_month(date(2026, 12, 14)) == date(2027, 1, 14)


async def test_catalog_activation_uses_the_billing_service_token():
    seen = []

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token":
            seen.append(request.content.decode())
            return httpx.Response(200, json={"access_token": "service-token", "expires_in": 300})
        seen.append(f"{request.method} {request.url.path} {request.content.decode()}")
        assert request.headers["Authorization"] == "Bearer service-token"
        return httpx.Response(200, json={"professionals": [{}, {}]})

    auth = ClientCredentials("http://keycloak/token", "billing-service", "secret")
    catalog = CatalogClient(
        httpx.AsyncClient(
            base_url="http://catalog", transport=httpx.MockTransport(handle), auth=auth
        )
    )
    business = uuid4()

    await catalog.set_active(business, False)
    count = await catalog.professional_count(business)

    assert count == 2
    assert seen == [
        "grant_type=client_credentials&client_id=billing-service&client_secret=secret",
        f'PUT /businesses/{business}/active {{"active":false}}',
        f"GET /businesses/{business} ",
    ]
