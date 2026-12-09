import asyncio
from datetime import UTC, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text, update

from booking.catalog_client import Business, Professional, Service, WorkingHours
from booking.main import create_app
from booking.models import Booking, OutboxEvent
from vagacerta_auth import AUDIENCE, TokenVerifier

TZ = ZoneInfo("America/Sao_Paulo")
TOMORROW = datetime.now(TZ).date() + timedelta(days=1)
PROFESSIONAL = Professional(
    id=uuid4(),
    name="Rafael Costa",
    working_hours=[WorkingHours(weekday=d, start=time(9), end=time(12)) for d in range(7)],
)
SERVICE = Service(id=uuid4(), name="Corte", duration_minutes=60, price_cents=4500)
BUSINESS = Business(
    id=uuid4(),
    name="Barbearia Teste",
    address="Rua A, 1",
    timezone=str(TZ),
    email="dono@barbearia.com",
    phone="(11) 98888-7777",
    professionals=[PROFESSIONAL],
    services=[SERVICE],
)
SCHEDULE = {
    "business_id": str(BUSINESS.id),
    "professional_id": str(PROFESSIONAL.id),
    "service_id": str(SERVICE.id),
}


ISSUER = "http://keycloak.test/realms/vagacerta"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(*roles: str, businesses: tuple[str, ...] = ()) -> dict[str, str]:
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "exp": datetime.now(UTC) + timedelta(minutes=5),
        "realm_access": {"roles": list(roles)},
        "businesses": list(businesses),
    }
    return {"Authorization": f"Bearer {jwt.encode(claims, KEY, algorithm='RS256')}"}


class FakeCatalog:
    business = BUSINESS

    async def get_business(self, business_id):
        return self.business if business_id == BUSINESS.id else None


def booking(hour: int, minute: int = 0, **overrides):
    starts_at = datetime.combine(TOMORROW, time(hour, minute), TZ)
    return {
        **SCHEDULE,
        "starts_at": starts_at.isoformat(),
        "customer_name": "Maria Silva",
        "customer_email": "maria@example.com",
        "customer_phone": "(11) 98765-4321",
        **overrides,
    }


async def free_hours(client) -> list[str]:
    response = await client.get("/availability", params={**SCHEDULE, "date": str(TOMORROW)})
    return [
        datetime.fromisoformat(s).astimezone(TZ).strftime("%H:%M") for s in response.json()["slots"]
    ]


@pytest.fixture(scope="module")
def app(database_url):
    return create_app(
        database_url, FakeCatalog(), TokenVerifier(ISSUER, lambda _: KEY.public_key())
    )


@pytest.fixture
async def client(app):
    async with AsyncClient(
        transport=ASGITransport(app), base_url="http://test", headers=token("booking-holds")
    ) as client:
        yield client
    async with app.state.sessionmaker() as session:
        await session.execute(text("TRUNCATE bookings, outbox, time_blocks"))
        await session.commit()


@pytest.fixture
def rules(app):
    """Troca as regras de agenda do estabelecimento durante um teste."""

    def apply(**fields):
        app.state.catalog.business = BUSINESS.model_copy(update=fields)

    yield apply
    app.state.catalog.business = BUSINESS


async def test_offers_every_slot_of_an_empty_day(client):
    assert await free_hours(client) == ["09:00", "09:30", "10:00", "10:30", "11:00"]


async def test_booked_time_leaves_availability(client):
    response = await client.post("/bookings", json=booking(10))

    assert response.status_code == 201
    assert response.json()["status"] == "confirmed"
    assert await free_hours(client) == ["09:00", "11:00"]


async def test_overlapping_booking_is_rejected(client):
    await client.post("/bookings", json=booking(9))

    response = await client.post("/bookings", json=booking(9, 30))

    assert response.status_code == 409


async def test_only_one_of_many_simultaneous_requests_gets_the_slot(client):
    responses = await asyncio.gather(
        *(
            client.post("/bookings", json=booking(10, customer_name=f"Cliente {i}"))
            for i in range(40)
        ),
        return_exceptions=True,
    )

    assert sorted(getattr(r, "status_code", 500) for r in responses) == [201] + [409] * 39


async def test_rejects_time_outside_working_hours(client):
    response = await client.post("/bookings", json=booking(13))

    assert response.status_code == 422


async def test_rejects_unknown_professional(client):
    response = await client.post("/bookings", json=booking(9, professional_id=str(uuid4())))

    assert response.status_code == 404


async def test_cancelled_time_can_be_booked_again(client):
    created = (await client.post("/bookings", json=booking(9))).json()

    cancelled = await client.post(f"/bookings/{created['id']}/cancel")

    assert cancelled.json()["status"] == "cancelled"
    assert "09:00" in await free_hours(client)
    assert (await client.post("/bookings", json=booking(9))).status_code == 201


async def test_unknown_booking_returns_404(client):
    assert (await client.get(f"/bookings/{uuid4()}")).status_code == 404


async def outbox(app) -> list[dict]:
    async with app.state.sessionmaker() as session:
        return [e.payload for e in await session.scalars(select(OutboxEvent).order_by("id"))]


async def test_booking_and_cancellation_are_recorded_in_the_outbox(app, client):
    created = (await client.post("/bookings", json=booking(9))).json()
    await client.post(f"/bookings/{created['id']}/cancel")
    await client.post(f"/bookings/{created['id']}/cancel")

    events = await outbox(app)

    assert [e["type"] for e in events] == ["booking.created", "booking.cancelled"]
    assert {e["data"]["booking_id"] for e in events} == {created["id"]}
    assert events[0]["data"]["professional_name"] == "Rafael Costa"
    assert events[0]["data"]["customer_email"] == "maria@example.com"


async def test_rejected_booking_publishes_nothing(app, client):
    await client.post("/bookings", json=booking(9))

    await client.post("/bookings", json=booking(9, 30))

    assert len(await outbox(app)) == 1


def hold(hour: int, minute: int = 0):
    return {**booking(hour, minute), "hold_minutes": 15}


async def expire(app, booking_id):
    async with app.state.sessionmaker() as session:
        await session.execute(
            update(Booking)
            .where(Booking.id == booking_id)
            .values(hold_expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        await session.commit()


async def test_hold_blocks_the_slot_until_confirmed(app, client):
    held = (await client.post("/holds", json=hold(9))).json()

    blocked = await client.post("/bookings", json=booking(9))
    confirmed = await client.post(f"/bookings/{held['id']}/confirm")

    assert held["status"] == "held"
    assert blocked.status_code == 409
    assert "09:00" not in await free_hours(client)
    assert confirmed.json()["status"] == "confirmed"
    assert [e["type"] for e in await outbox(app)] == ["booking.created"]


async def test_released_hold_frees_the_slot(client):
    held = (await client.post("/holds", json=hold(9))).json()

    released = await client.post(f"/bookings/{held['id']}/release")

    assert released.json()["status"] == "released"
    assert "09:00" in await free_hours(client)


async def test_expired_hold_cannot_be_confirmed_and_no_longer_blocks(app, client):
    held = (await client.post("/holds", json=hold(9))).json()
    await expire(app, held["id"])

    confirmed = await client.post(f"/bookings/{held['id']}/confirm")

    assert confirmed.status_code == 409
    assert "09:00" in await free_hours(client)
    assert (await client.post("/bookings", json=booking(9))).status_code == 201


async def test_only_confirmed_bookings_can_be_cancelled(client):
    held = (await client.post("/holds", json=hold(9))).json()

    assert (await client.post(f"/bookings/{held['id']}/cancel")).status_code == 409


async def test_cancellation_event_carries_the_freed_slot(app, client):
    created = (await client.post("/bookings", json=booking(10))).json()
    await client.post(f"/bookings/{created['id']}/cancel")

    data = (await outbox(app))[-1]["data"]

    assert data["professional_id"] == str(PROFESSIONAL.id)
    assert datetime.fromisoformat(data["starts_at"]) == datetime.combine(TOMORROW, time(10), TZ)


async def test_saga_commands_require_the_waitlist_service_role(client):
    anonymous = await client.post("/holds", json=hold(9), headers={"Authorization": ""})
    owner = await client.post("/holds", json=hold(9), headers=token("owner"))

    assert (anonymous.status_code, owner.status_code) == (401, 403)


async def test_owner_sees_bookings_and_holds_of_the_day(client):
    await client.post("/holds", json=hold(10))
    await client.post("/bookings", json=booking(9))

    agenda = await client.get(
        f"/businesses/{BUSINESS.id}/agenda",
        params={"date": str(TOMORROW)},
        headers=token("owner", businesses=(str(BUSINESS.id),)),
    )

    assert [b["status"] for b in agenda.json()] == ["confirmed", "held"]


async def test_owner_cannot_see_another_business_agenda(client):
    agenda = await client.get(
        f"/businesses/{BUSINESS.id}/agenda",
        params={"date": str(TOMORROW)},
        headers=token("owner", businesses=(str(uuid4()),)),
    )

    assert agenda.status_code == 403


async def past_visit(app) -> Booking:
    starts_at = datetime.combine(TOMORROW - timedelta(days=2), time(10), TZ)
    visit = Booking(
        id=uuid4(),
        **SCHEDULE,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=1),
        customer_name="Paciente Antigo",
        customer_email="antigo@example.com",
        status="confirmed",
    )
    async with app.state.sessionmaker() as session:
        session.add(visit)
        await session.commit()
    return visit


async def test_owner_records_that_the_customer_came(app, client):
    visit = await past_visit(app)
    owner = token("owner", businesses=(str(BUSINESS.id),))

    response = await client.post(
        f"/bookings/{visit.id}/outcome", json={"outcome": "completed"}, headers=owner
    )
    agenda = await client.get(
        f"/businesses/{BUSINESS.id}/agenda",
        params={"date": str(visit.starts_at.date())},
        headers=owner,
    )

    assert response.json()["status"] == "completed"
    assert [b["status"] for b in agenda.json()] == ["completed"]
    async with app.state.sessionmaker() as session:
        types = (await session.scalars(select(OutboxEvent.payload["type"].astext))).all()
    assert types == ["booking.completed"]


async def test_attendance_waits_for_the_visit_and_its_owner(app, client):
    upcoming = (await client.post("/bookings", json=booking(9))).json()
    visit = await past_visit(app)

    too_early = await client.post(
        f"/bookings/{upcoming['id']}/outcome",
        json={"outcome": "no_show"},
        headers=token("owner", businesses=(str(BUSINESS.id),)),
    )
    stranger = await client.post(
        f"/bookings/{visit.id}/outcome",
        json={"outcome": "no_show"},
        headers=token("owner", businesses=(str(uuid4()),)),
    )

    assert (too_early.status_code, stranger.status_code) == (409, 403)


OWNER = token("owner", businesses=(str(BUSINESS.id),))


async def test_phone_is_stored_in_e164_and_sent_in_the_event(app, client):
    masked = await client.post("/bookings", json=booking(9))
    plain = await client.post("/bookings", json=booking(11, customer_phone="+55 21 3456-7890"))

    assert masked.json()["customer_phone"] == "+5511987654321"
    assert plain.json()["customer_phone"] == "+552134567890"
    assert (await outbox(app))[0]["data"]["customer_phone"] == "+5511987654321"


@pytest.mark.parametrize("phone", [None, "", "1234", "(00) 98765-4321", "11 8765-43210"])
async def test_site_booking_requires_a_valid_phone(client, phone):
    response = await client.post("/bookings", json=booking(9, customer_phone=phone))

    assert response.status_code == 422


async def test_minimum_notice_and_booking_window_are_enforced(client, rules):
    rules(min_advance_minutes=48 * 60)
    too_soon = await client.post("/bookings", json=booking(9))
    soon_slots = await free_hours(client)
    rules(max_advance_days=0)
    too_far = await client.post("/bookings", json=booking(9))

    assert too_soon.status_code == 422
    assert "antecedência" in too_soon.json()["detail"]
    assert soon_slots == []
    assert too_far.status_code == 422


async def test_buffer_between_appointments_is_kept_free(client, rules):
    rules(buffer_minutes=30)
    await client.post("/bookings", json=booking(9))

    assert await free_hours(client) == ["10:30", "11:00"]
    assert (await client.post("/bookings", json=booking(10))).status_code == 409


async def test_inactive_business_takes_no_bookings(client, rules):
    rules(active=False)

    response = await client.post("/bookings", json=booking(9))

    assert response.status_code == 422
    assert await free_hours(client) == []


async def test_customer_cannot_cancel_after_the_deadline(client, rules):
    created = (await client.post("/bookings", json=booking(9))).json()
    rules(cancel_deadline_hours=48)

    response = await client.post(f"/bookings/{created['id']}/cancel")

    assert response.status_code == 409
    assert "48 horas antes" in response.json()["detail"]


async def test_owner_cancels_after_the_customer_deadline(client, rules):
    created = (await client.post("/bookings", json=booking(9))).json()
    rules(cancel_deadline_hours=48)

    stranger = await client.post(
        f"/bookings/{created['id']}/cancel-by-owner",
        headers=token("owner", businesses=(str(uuid4()),)),
    )
    owner = await client.post(f"/bookings/{created['id']}/cancel-by-owner", headers=OWNER)

    assert stranger.status_code == 403
    assert owner.json()["status"] == "cancelled"


def block(start: int, end: int, **fields):
    return {
        "starts_at": datetime.combine(TOMORROW, time(start), TZ).isoformat(),
        "ends_at": datetime.combine(TOMORROW, time(end), TZ).isoformat(),
        "reason": "Almoço",
        **fields,
    }


async def test_block_leaves_availability_and_prevents_booking(client):
    created = await client.post(
        f"/businesses/{BUSINESS.id}/blocks",
        json=block(10, 11, professional_id=str(PROFESSIONAL.id)),
        headers=OWNER,
    )

    site = await client.post("/bookings", json=booking(10))
    manual = await client.post(
        f"/businesses/{BUSINESS.id}/bookings", json=booking(10, customer_phone=None), headers=OWNER
    )

    assert created.status_code == 201
    assert await free_hours(client) == ["09:00", "11:00"]
    assert (site.status_code, manual.status_code) == (409, 409)


async def test_business_wide_block_is_listed_and_can_be_removed(client):
    created = (
        await client.post(f"/businesses/{BUSINESS.id}/blocks", json=block(9, 12), headers=OWNER)
    ).json()
    blocked = await free_hours(client)
    listed = await client.get(
        f"/businesses/{BUSINESS.id}/blocks", params={"date": str(TOMORROW)}, headers=OWNER
    )

    removed = await client.delete(
        f"/businesses/{BUSINESS.id}/blocks/{created['id']}", headers=OWNER
    )

    assert blocked == []
    assert [b["reason"] for b in listed.json()] == ["Almoço"]
    assert removed.status_code == 204
    assert len(await free_hours(client)) == 5


async def test_block_must_end_after_it_starts_and_belong_to_the_owner(client):
    backwards = await client.post(
        f"/businesses/{BUSINESS.id}/blocks", json=block(11, 10), headers=OWNER
    )
    stranger = await client.post(
        f"/businesses/{BUSINESS.id}/blocks",
        json=block(9, 10),
        headers=token("owner", businesses=(str(uuid4()),)),
    )

    assert (backwards.status_code, stranger.status_code) == (422, 403)


async def test_owner_books_a_walk_in_ignoring_the_notice_rules(app, client, rules):
    rules(min_advance_minutes=48 * 60)
    walk_in = {**SCHEDULE, "starts_at": booking(9)["starts_at"], "customer_name": "João"}

    created = await client.post(f"/businesses/{BUSINESS.id}/bookings", json=walk_in, headers=OWNER)
    after_hours = await client.post(
        f"/businesses/{BUSINESS.id}/bookings",
        json={**walk_in, "starts_at": booking(13)["starts_at"]},
        headers=OWNER,
    )

    assert created.status_code == 201
    assert after_hours.status_code == 422
    assert (await outbox(app))[0]["data"]["customer_email"] is None


async def test_events_carry_the_owner_contact_and_whether_the_owner_acted(app, client):
    site = (await client.post("/bookings", json=booking(9))).json()
    await client.post(
        f"/bookings/{site['id']}/reschedule-by-customer",
        json={"starts_at": booking(11)["starts_at"]},
    )
    await client.post(f"/bookings/{site['id']}/cancel")
    walk_in = (
        await client.post(
            f"/businesses/{BUSINESS.id}/bookings",
            json={**SCHEDULE, "starts_at": booking(10)["starts_at"], "customer_name": "João"},
            headers=OWNER,
        )
    ).json()
    await client.post(
        f"/bookings/{walk_in['id']}/reschedule",
        json={"starts_at": booking(11)["starts_at"]},
        headers=OWNER,
    )
    await client.post(f"/bookings/{walk_in['id']}/cancel-by-owner", headers=OWNER)

    events = await outbox(app)

    assert events[0]["data"]["business_email"] == "dono@barbearia.com"
    assert events[0]["data"]["business_phone"] == "+5511988887777"
    assert [(e["type"], e["data"]["by_owner"]) for e in events] == [
        ("booking.created", False),
        ("booking.rescheduled", False),
        ("booking.cancelled", False),
        ("booking.created", True),
        ("booking.rescheduled", True),
        ("booking.cancelled", True),
    ]


async def test_manual_booking_requires_the_owner(client):
    response = await client.post(f"/businesses/{BUSINESS.id}/bookings", json=booking(9))

    assert response.status_code == 403


async def test_reschedule_moves_the_booking_and_frees_the_old_time(app, client):
    created = (await client.post("/bookings", json=booking(9))).json()

    moved = await client.post(
        f"/bookings/{created['id']}/reschedule",
        json={"starts_at": booking(11)["starts_at"]},
        headers=OWNER,
    )

    assert moved.json()["id"] == created["id"]
    assert await free_hours(client) == ["09:00", "09:30", "10:00"]
    rescheduled = (await outbox(app))[-1]
    assert rescheduled["type"] == "booking.rescheduled"
    assert rescheduled["data"]["customer_phone"] == "+5511987654321"
    assert rescheduled["data"]["previous_professional_id"] == str(PROFESSIONAL.id)
    assert datetime.fromisoformat(rescheduled["data"]["previous_starts_at"]) == datetime.combine(
        TOMORROW, time(9), TZ
    )


async def test_reschedule_can_overlap_its_own_time_but_not_others(client):
    first = (await client.post("/bookings", json=booking(9))).json()
    await client.post("/bookings", json=booking(11))

    shifted = await client.post(
        f"/bookings/{first['id']}/reschedule",
        json={"starts_at": booking(9, 30)["starts_at"]},
        headers=OWNER,
    )
    clash = await client.post(
        f"/bookings/{first['id']}/reschedule",
        json={"starts_at": booking(10, 30)["starts_at"]},
        headers=OWNER,
    )

    assert (shifted.status_code, clash.status_code) == (200, 409)


async def customer_reschedule(client, booking_id, hour, minute=0):
    return await client.post(
        f"/bookings/{booking_id}/reschedule-by-customer",
        json={"starts_at": booking(hour, minute)["starts_at"]},
    )


async def test_customer_reschedules_without_logging_in(app, client):
    created = (await client.post("/bookings", json=booking(9))).json()

    moved = await customer_reschedule(client, created["id"], 11)

    assert datetime.fromisoformat(moved.json()["starts_at"]) == datetime.combine(
        TOMORROW, time(11), TZ
    )
    assert await free_hours(client) == ["09:00", "09:30", "10:00"]
    rescheduled = (await outbox(app))[-1]
    assert rescheduled["type"] == "booking.rescheduled"
    assert rescheduled["data"]["professional_name"] == PROFESSIONAL.name


async def test_customer_cannot_reschedule_after_the_deadline(app, client, rules):
    created = (await client.post("/bookings", json=booking(9))).json()
    rules(cancel_deadline_hours=48)

    response = await customer_reschedule(client, created["id"], 11)

    assert response.status_code == 409
    assert "remarcar até 48 horas antes" in response.json()["detail"]
    assert [e["type"] for e in await outbox(app)] == ["booking.created"]


async def test_customer_reschedule_follows_the_booking_rules(client, rules):
    cancelled = (await client.post("/bookings", json=booking(11))).json()
    await client.post(f"/bookings/{cancelled['id']}/cancel")
    created = (await client.post("/bookings", json=booking(9))).json()
    await client.post("/bookings", json=booking(11))
    await client.post(f"/businesses/{BUSINESS.id}/blocks", json=block(10, 11), headers=OWNER)

    after_hours = await customer_reschedule(client, created["id"], 13)
    blocked = await customer_reschedule(client, created["id"], 10)
    taken = await customer_reschedule(client, created["id"], 11)
    not_confirmed = await customer_reschedule(client, cancelled["id"], 9)
    rules(min_advance_minutes=48 * 60, cancel_deadline_hours=0)
    too_soon = await customer_reschedule(client, created["id"], 9, 30)
    rules(active=False)
    inactive = await customer_reschedule(client, created["id"], 9, 30)

    assert [
        r.status_code for r in (after_hours, blocked, taken, not_confirmed, too_soon, inactive)
    ] == [422, 409, 409, 409, 422, 422]
    assert taken.json()["detail"] == "Esse horário já está ocupado"
    assert "antecedência" in too_soon.json()["detail"]


async def test_customer_reschedule_keeps_the_buffer(client, rules):
    rules(buffer_minutes=30)
    created = (await client.post("/bookings", json=booking(9))).json()
    await client.post("/bookings", json=booking(11))

    response = await customer_reschedule(client, created["id"], 10)

    assert response.status_code == 409


async def test_customers_are_grouped_by_contact(app, client):
    await client.post("/bookings", json=booking(9, customer_email="MARIA@example.com"))
    await client.post("/bookings", json=booking(10, customer_email="maria@example.com"))
    visit = await past_visit(app)
    await client.post(f"/bookings/{visit.id}/outcome", json={"outcome": "no_show"}, headers=OWNER)

    customers = await client.get(f"/businesses/{BUSINESS.id}/customers", headers=OWNER)

    assert [(c["name"], c["bookings"], c["no_shows"]) for c in customers.json()] == [
        ("Maria Silva", 2, 0),
        ("Paciente Antigo", 1, 1),
    ]


async def test_owner_erases_a_customer_and_keeps_the_history_anonymous(app, client):
    visit = await past_visit(app)
    await client.post(f"/bookings/{visit.id}/outcome", json={"outcome": "completed"}, headers=OWNER)
    async with app.state.sessionmaker() as session:
        session.add(
            OutboxEvent(
                topic="booking.events",
                key=str(visit.id),
                payload={
                    "type": "booking.created",
                    "data": {
                        "booking_id": str(visit.id),
                        "customer_name": "Paciente Antigo",
                        "customer_email": "antigo@example.com",
                        "customer_phone": None,
                    },
                },
            )
        )
        await session.commit()

    response = await client.post(
        f"/businesses/{BUSINESS.id}/customers/erase",
        json={"contact": "ANTIGO@example.com"},
        headers=OWNER,
    )

    assert response.status_code == 204
    async with app.state.sessionmaker() as session:
        erased = await session.get(Booking, visit.id)
        events = await session.scalars(select(OutboxEvent).where(OutboxEvent.key == str(visit.id)))
        data = [event.payload["data"] for event in events]
    assert (erased.customer_name, erased.customer_email, erased.customer_phone) == (
        "Cliente removido",
        None,
        None,
    )
    assert erased.status == "completed"
    assert {"booking_id": str(visit.id)} in data
    assert not any(key.startswith("customer_") for item in data for key in item)
    customers = await client.get(f"/businesses/{BUSINESS.id}/customers", headers=OWNER)
    assert customers.json() == []


async def test_customer_with_upcoming_booking_is_not_erased(client):
    await client.post("/bookings", json=booking(9))

    response = await client.post(
        f"/businesses/{BUSINESS.id}/customers/erase",
        json={"contact": "maria@example.com"},
        headers=OWNER,
    )

    assert response.status_code == 409


async def test_only_the_owner_erases_customers(client):
    other = token("owner", businesses=(str(uuid4()),))

    response = await client.post(
        f"/businesses/{BUSINESS.id}/customers/erase",
        json={"contact": "x@example.com"},
        headers=other,
    )

    assert response.status_code == 403


async def test_erasing_an_unknown_customer_is_not_found(client):
    response = await client.post(
        f"/businesses/{BUSINESS.id}/customers/erase",
        json={"contact": "ninguem@example.com"},
        headers=OWNER,
    )

    assert response.status_code == 404
