from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from testcontainers.community.postgres import PostgresContainer

from catalog.keycloak import KeycloakAdmin
from catalog.main import create_app
from vagacerta_auth import AUDIENCE, TokenVerifier

BUSINESS = {
    "name": "Barbearia Teste",
    "category": "barbearia",
    "description": "Cortes e barba",
    "address": "Rua A, 1",
}
PROFESSIONAL = {
    "name": "Rafael",
    "specialty": "Barbeiro",
    "working_hours": [
        {"weekday": 1, "start": "09:00", "end": "12:00"},
        {"weekday": 1, "start": "13:00", "end": "18:00"},
    ],
}
SERVICE = {"name": "Corte", "duration_minutes": 30, "price_cents": 4500}


ISSUER = "http://keycloak.test/realms/vagacerta"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
KEYCLOAK_CALLS: list[str] = []


def token(*roles: str, sub: str = "user-1", businesses: tuple[str, ...] = ()) -> dict[str, str]:
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "exp": datetime.now(UTC) + timedelta(minutes=5),
        "sub": sub,
        "email": f"{sub}@example.com",
        "realm_access": {"roles": list(roles)},
        "businesses": list(businesses),
    }
    return {"Authorization": f"Bearer {jwt.encode(claims, KEY, algorithm='RS256')}"}


def fake_keycloak(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/token":
        KEYCLOAK_CALLS.append(f"token {request.content.decode()}")
        return httpx.Response(200, json={"access_token": "service-token", "expires_in": 300})
    KEYCLOAK_CALLS.append(f"{request.method} {request.url.path} {request.content.decode()}")
    if request.method == "POST" and request.url.path == "/admin/realms/vagacerta/groups":
        return httpx.Response(
            201, headers={"Location": "http://keycloak/admin/realms/vagacerta/groups/g-1"}
        )
    if "broken" in request.url.path:
        return httpx.Response(500)
    return httpx.Response(204)


@pytest.fixture(scope="module")
def app():
    with PostgresContainer("postgres:17-alpine", driver="asyncpg") as postgres:
        url = postgres.get_connection_url()
        config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
        config.set_main_option("sqlalchemy.url", url)
        command.upgrade(config, "head")
        keycloak = KeycloakAdmin(
            httpx.AsyncClient(
                base_url="http://keycloak/admin/realms/vagacerta",
                transport=httpx.MockTransport(fake_keycloak),
            ),
            "http://keycloak/token",
            "catalog-secret",
        )
        yield create_app(url, TokenVerifier(ISSUER, lambda _: KEY.public_key()), keycloak)


@pytest.fixture
async def client(app):
    KEYCLOAK_CALLS.clear()
    async with AsyncClient(
        transport=ASGITransport(app), base_url="http://test", headers=token("admin")
    ) as client:
        yield client
    async with app.state.sessionmaker() as session:
        await session.execute(text("TRUNCATE businesses CASCADE"))
        await session.commit()


async def test_business_detail_includes_professionals_and_services(client):
    business = (await client.post("/businesses", json=BUSINESS)).json()

    professional = await client.post(
        f"/businesses/{business['id']}/professionals", json=PROFESSIONAL
    )
    service = await client.post(f"/businesses/{business['id']}/services", json=SERVICE)
    detail = (await client.get(f"/businesses/{business['id']}")).json()

    assert professional.status_code == service.status_code == 201
    assert business["timezone"] == "America/Sao_Paulo"
    assert detail["professionals"] == [professional.json()]
    assert detail["professionals"][0]["working_hours"][0] == {
        "weekday": 1,
        "start": "09:00:00",
        "end": "12:00:00",
    }
    assert detail["services"] == [service.json()]


async def test_new_business_gets_the_contract_defaults_and_a_slug_from_its_name(client):
    first = (await client.post("/businesses", json={**BUSINESS, "name": "Espaço Zé!"})).json()
    second = (await client.post("/businesses", json={**BUSINESS, "name": "Espaço Zé"})).json()

    assert (first["slug"], second["slug"]) == ("espaco-ze", "espaco-ze-2")
    assert {key: first[key] for key in ("phone", "active", "min_advance_minutes")} == {
        "phone": "",
        "active": True,
        "min_advance_minutes": 60,
    }
    assert (first["max_advance_days"], first["cancel_deadline_hours"]) == (60, 2)
    assert first["buffer_minutes"] == 0


async def test_finds_business_by_slug(client):
    business = (await client.post("/businesses", json={**BUSINESS, "slug": "barba-boa"})).json()

    found = await client.get("/businesses/by-slug/barba-boa")
    missing = await client.get("/businesses/by-slug/nao-existe")

    assert found.json()["id"] == business["id"]
    assert found.json()["professionals"] == []
    assert missing.status_code == 404


async def test_rejects_invalid_or_repeated_slug(client):
    await client.post("/businesses", json={**BUSINESS, "slug": "barba-boa"})

    repeated = await client.post("/businesses", json={**BUSINESS, "slug": "barba-boa"})
    invalid = await client.post("/businesses", json={**BUSINESS, "slug": "Barba Boa"})

    assert repeated.status_code == 409
    assert invalid.status_code == 422


async def test_lists_only_active_businesses_by_name(client):
    for name in ("Studio Zeta", "Clínica Alfa", "Salão Fechado"):
        business = (await client.post("/businesses", json={**BUSINESS, "name": name})).json()
    await client.put(
        f"/businesses/{business['id']}/active", json={"active": False}, headers=token("billing")
    )

    response = await client.get("/businesses")

    assert [business["name"] for business in response.json()] == ["Clínica Alfa", "Studio Zeta"]


async def test_only_billing_changes_active(client):
    business = (await client.post("/businesses", json=BUSINESS)).json()
    url = f"/businesses/{business['id']}/active"

    by_admin = await client.put(url, json={"active": False})
    by_owner = await client.put(
        url, json={"active": False}, headers=token("owner", businesses=(business["id"],))
    )
    by_billing = await client.put(url, json={"active": False}, headers=token("billing"))

    assert by_admin.status_code == by_owner.status_code == 403
    assert by_billing.json()["active"] is False


async def test_owner_creates_their_business_and_joins_its_group(client):
    response = await client.post(
        "/me/business", json={**BUSINESS, "phone": "44999990000"}, headers=token("owner")
    )
    business = response.json()
    mine = await client.get(
        "/me/business", headers=token("owner", businesses=(business["id"],), sub="other")
    )

    assert response.status_code == 201
    assert (business["slug"], business["phone"]) == ("barbearia-teste", "44999990000")
    assert KEYCLOAK_CALLS == [
        "token grant_type=client_credentials&client_id=catalog-service"
        "&client_secret=catalog-secret",
        f'POST /admin/realms/vagacerta/groups {{"name":"{business["id"]}"}}',
        "PUT /admin/realms/vagacerta/users/user-1/groups/g-1 ",
    ]
    assert mine.json() == business


async def test_owner_finds_their_business_by_owner_id_before_the_token_has_the_group(client):
    business = (await client.post("/me/business", json=BUSINESS, headers=token("owner"))).json()

    mine = await client.get("/me/business", headers=token("owner"))
    none = await client.get("/me/business", headers=token("owner", sub="user-2"))

    assert mine.json()["id"] == business["id"]
    assert none.status_code == 404


async def test_owner_creates_only_one_business(client):
    await client.post("/me/business", json=BUSINESS, headers=token("owner"))

    again = await client.post("/me/business", json=BUSINESS, headers=token("owner"))
    seeded = await client.post(
        "/me/business", json=BUSINESS, headers=token("owner", sub="u2", businesses=("x",))
    )

    assert again.status_code == seeded.status_code == 409


async def test_business_is_not_saved_when_keycloak_fails(client):
    response = await client.post(
        "/me/business", json=BUSINESS, headers=token("owner", sub="broken")
    )

    assert response.status_code == 503
    assert (await client.get("/businesses")).json() == []


async def test_owner_edits_their_business_and_rules(client):
    business = (await client.post("/businesses", json=BUSINESS)).json()
    await client.post("/businesses", json={**BUSINESS, "slug": "ocupado"})
    owner = token("owner", businesses=(business["id"],))
    url = f"/businesses/{business['id']}"

    updated = await client.patch(
        url, json={"name": "Barbearia Nova", "slug": "nova", "buffer_minutes": 10}, headers=owner
    )
    taken = await client.patch(url, json={"slug": "ocupado"}, headers=owner)
    invalid = await client.patch(url, json={"max_advance_days": 0}, headers=owner)

    assert updated.status_code == 200
    assert (updated.json()["name"], updated.json()["slug"]) == ("Barbearia Nova", "nova")
    assert (updated.json()["buffer_minutes"], updated.json()["address"]) == (10, "Rua A, 1")
    assert taken.status_code == 409
    assert invalid.status_code == 422


async def test_owner_manages_services_and_professionals(client):
    business = (await client.post("/businesses", json=BUSINESS)).json()
    owner = token("owner", businesses=(business["id"],))
    base = f"/businesses/{business['id']}"
    service = (await client.post(f"{base}/services", json=SERVICE, headers=owner)).json()
    professional = (
        await client.post(f"{base}/professionals", json=PROFESSIONAL, headers=owner)
    ).json()

    new_hours = [{"weekday": 5, "start": "08:00:00", "end": "12:00:00"}]
    updated_professional = await client.put(
        f"{base}/professionals/{professional['id']}",
        json={**PROFESSIONAL, "name": "Rafael Costa", "working_hours": new_hours},
        headers=owner,
    )
    await client.put(
        f"{base}/services/{service['id']}", json={**SERVICE, "price_cents": 5000}, headers=owner
    )
    detail = (await client.get(base)).json()
    deleted = await client.delete(f"{base}/services/{service['id']}", headers=owner)
    await client.delete(f"{base}/professionals/{professional['id']}", headers=owner)
    after = (await client.get(base)).json()

    assert updated_professional.json()["working_hours"] == new_hours
    assert detail["professionals"][0]["name"] == "Rafael Costa"
    assert detail["services"][0]["price_cents"] == 5000
    assert deleted.status_code == 204
    assert after["professionals"] == after["services"] == []


async def test_owner_cannot_change_another_business(client):
    business = (await client.post("/businesses", json=BUSINESS)).json()
    other = (await client.post("/businesses", json={**BUSINESS, "name": "Outro"})).json()
    owner = token("owner", businesses=(other["id"],))
    base = f"/businesses/{business['id']}"
    service = (await client.post(f"{base}/services", json=SERVICE)).json()

    responses = [
        await client.patch(base, json={"name": "Invadido"}, headers=owner),
        await client.post(f"{base}/services", json=SERVICE, headers=owner),
        await client.post(f"{base}/professionals", json=PROFESSIONAL, headers=owner),
        await client.delete(f"{base}/services/{service['id']}", headers=owner),
    ]
    # O serviço é de outro estabelecimento: pelo caminho do dono, ele não existe.
    through_own = await client.delete(
        f"/businesses/{other['id']}/services/{service['id']}", headers=owner
    )

    assert [response.status_code for response in responses] == [403] * 4
    assert through_own.status_code == 404


async def test_unknown_business_returns_404(client):
    unknown = uuid4()

    assert (await client.get(f"/businesses/{unknown}")).status_code == 404
    assert (
        await client.post(f"/businesses/{unknown}/professionals", json=PROFESSIONAL)
    ).status_code == 404


async def test_rejects_working_hours_that_end_before_they_start(client):
    business = (await client.post("/businesses", json=BUSINESS)).json()
    invalid = {**PROFESSIONAL, "working_hours": [{"weekday": 1, "start": "18:00", "end": "09:00"}]}

    response = await client.post(f"/businesses/{business['id']}/professionals", json=invalid)

    assert response.status_code == 422


async def test_rejects_unknown_timezone(client):
    response = await client.post("/businesses", json={**BUSINESS, "timezone": "Mars/Olympus"})

    assert response.status_code == 422


async def test_changes_require_an_admin_token(client):
    anonymous = await client.post("/businesses", json=BUSINESS, headers={"Authorization": ""})
    owner = await client.post("/businesses", json=BUSINESS, headers=token("owner"))
    forged = await client.post(
        "/businesses",
        json=BUSINESS,
        headers={"Authorization": f"Bearer {jwt.encode({'aud': AUDIENCE}, 'secret')}"},
    )
    customer = await client.post("/me/business", json=BUSINESS, headers=token())

    assert anonymous.status_code == 401
    assert owner.status_code == 403
    assert forged.status_code == 401
    assert customer.status_code == 403


PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 100
WEBP = b"RIFF\0\0\0\0WEBPVP8 " + b"\0" * 100


def path(url):
    return url.removeprefix("/api/catalog")


async def test_owner_e_mail_comes_from_the_token_and_can_be_changed(client):
    business = (await client.post("/me/business", json=BUSINESS, headers=token("owner"))).json()
    owner = token("owner", businesses=(business["id"],))
    url = f"/businesses/{business['id']}"

    changed = await client.patch(url, json={"email": "avisos@barbearia.com"}, headers=owner)
    invalid = await client.patch(url, json={"email": "barbearia"}, headers=owner)
    cleared = await client.patch(url, json={"email": ""}, headers=owner)

    assert business["email"] == "user-1@example.com"
    assert changed.json()["email"] == "avisos@barbearia.com"
    assert invalid.status_code == 422
    assert cleared.json()["email"] == ""


async def test_owner_uploads_replaces_and_removes_the_logo(client):
    business = (await client.post("/businesses", json=BUSINESS)).json()
    owner = token("owner", businesses=(business["id"],))
    url = f"/businesses/{business['id']}/logo"

    first = (await client.put(url, content=PNG, headers=owner)).json()["logo_url"]
    second = (await client.put(url, content=WEBP, headers=owner)).json()["logo_url"]
    image = await client.get(path(second))
    replaced = await client.get(path(first))
    detail = (await client.get(f"/businesses/{business['id']}")).json()
    removed = await client.delete(url, headers=owner)

    assert business["logo_url"] is None
    assert detail["logo_url"] == second
    assert (image.content, image.headers["content-type"]) == (WEBP, "image/webp")
    assert "immutable" in image.headers["cache-control"]
    assert replaced.status_code == 404
    assert removed.status_code == 204
    assert (await client.get(f"/businesses/{business['id']}")).json()["logo_url"] is None
    assert (await client.get(path(second))).status_code == 404


async def test_rejects_images_that_are_not_png_jpeg_or_webp_or_exceed_1_mb(client):
    business = (await client.post("/businesses", json=BUSINESS)).json()
    url = f"/businesses/{business['id']}/logo"

    gif = await client.put(url, content=b"GIF89a" + b"\0" * 100)
    large = await client.put(url, content=PNG + b"\0" * 1024 * 1024)
    other_owner = await client.put(url, content=PNG, headers=token("owner", businesses=("x",)))

    assert gif.status_code == 415
    assert large.status_code == 413
    assert other_owner.status_code == 403


async def test_owner_manages_professional_photos(client):
    business = (await client.post("/businesses", json=BUSINESS)).json()
    base = f"/businesses/{business['id']}/professionals"
    professional = (await client.post(base, json=PROFESSIONAL)).json()
    url = f"{base}/{professional['id']}/photo"

    photo = (await client.put(url, content=b"\xff\xd8\xff" + b"\0" * 100)).json()["photo_url"]
    detail = (await client.get(f"/businesses/{business['id']}")).json()
    image = await client.get(path(photo))
    removed = await client.delete(url)
    again = (await client.put(url, content=PNG)).json()["photo_url"]
    await client.delete(f"{base}/{professional['id']}")

    assert professional["photo_url"] is None
    assert detail["professionals"][0]["photo_url"] == photo
    assert image.headers["content-type"] == "image/jpeg"
    assert removed.status_code == 204
    assert (await client.get(path(photo))).status_code == 404
    assert (await client.get(path(again))).status_code == 404


async def test_site_paths_are_not_business_slugs(client):
    chosen = await client.post("/businesses", json={**BUSINESS, "slug": "termos"})
    generated = await client.post("/businesses", json={**BUSINESS, "name": "Painel"})

    assert chosen.status_code == 409
    assert generated.json()["slug"] == "painel-2"
