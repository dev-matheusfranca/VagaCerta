"""Dados de demonstração.

Clínica: o próximo dia útil da Dra. Fernanda lotado (lista de espera) e 30 dias de histórico.
Barbearia: 30 dias de histórico com clientes que voltam, os próximos 14 dias com agenda, almoço,
folga e cancelamentos, um dia lotado do Diego e uma vaga que a lista de espera já recuperou.
Tudo passa pelo outbox, como um agendamento real: os outros serviços também enxergam a demo.
"""

import asyncio
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from itertools import cycle
from random import Random
from unicodedata import normalize
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from booking.catalog_client import Business, CatalogClient, Professional, Service
from booking.domain import SLOT_STEP, available_slots
from booking.events import booking_cancelled, booking_created, booking_outcome
from booking.main import CATALOG_URL, DATABASE_URL
from booking.models import Booking, TimeBlock

CLINIC_ID = UUID("711fa378-fb4e-429e-bd5e-6a3f856ab875")
PATIENTS = (
    "Ana Souza", "Bruno Lima", "Carla Mendes", "Daniel Rocha",
    "Elisa Prado", "Felipe Nunes", "Gabriela Reis", "Henrique Alves",
    "Isabela Torres", "João Pedro Silva", "Karina Duarte", "Leonardo Castro",
    "Marina Lopes", "Natália Freitas", "Otávio Ramos", "Patrícia Gomes",
)  # fmt: skip
# Chance de um horário estar ocupado: cheio cedo e no fim da tarde, vazio perto do almoço.
DEMAND = {8: 0.9, 9: 0.75, 10: 0.6, 11: 0.45, 13: 0.4, 14: 0.5, 15: 0.65, 16: 0.85, 17: 0.9}
BUSY_DAYS = {0: 1.0, 4: 0.95}  # segunda e sexta; os outros dias valem 0,75
NO_SHOW_RATE = 0.12

BARBERSHOP_ID = UUID("6384a99a-146a-4b11-8e9b-db99b79e8fd2")
# O seed da lista de espera acha por esses ids o dia lotado do Diego e a vaga recuperada pela fila.
FULL_DAY_BOOKING_ID = UUID("3b225f4b-70fc-4f33-9666-9ac683e3bbdc")
RECOVERED_BOOKING_ID = UUID("d2029688-7fe4-4692-ad3a-56ddfc2c2678")
CUSTOMERS = (
    # Os dez primeiros são clientes fixos, que voltam a cada duas ou três semanas.
    "Lucas Ferreira", "Gustavo Oliveira", "Thiago Santos", "André Carvalho",
    "Rodrigo Martins", "Eduardo Ribeiro", "Marcelo Araújo", "Vitor Hugo Lima",
    "Ricardo Gomes", "Fábio Nascimento",
    "Pedro Henrique Alves", "Mateus Cardoso", "Leandro Pires", "Rafael Moura",
    "Bruno Teixeira", "Diego Fernandes", "Gabriel Rocha", "Felipe Barros",
    "Caio Mendes", "Renato Dias", "Igor Batista", "Murilo Campos",
    "Otávio Freitas", "Samuel Correia", "Henrique Lopes", "Júlio César Prado",
    "Wesley Cunha", "Alexandre Pinto", "Daniel Moreira", "Paulo Vieira",
)  # fmt: skip
CUSTOMER_WEIGHTS = [6] * 10 + [1] * (len(CUSTOMERS) - 10)
# Quem costuma faltar: a lista de clientes mostra as faltas concentradas em poucas pessoas.
FLAKY = {"Igor Batista", "Wesley Cunha", "Caio Mendes"}
WAITLISTED = "Leonardo Teixeira"  # entrou na fila e ficou com a vaga cancelada
BARBER_DEMAND = {
    9: 0.35, 10: 0.4, 11: 0.5, 12: 0.45, 13: 0.35, 14: 0.4,
    15: 0.5, 16: 0.6, 17: 0.85, 18: 0.95, 19: 0.9,
}  # fmt: skip
BARBER_DAYS = {1: 0.7, 2: 0.75, 3: 0.8, 4: 0.95, 5: 1.0}  # terça a sábado
SERVICE_MIX = {"Corte masculino": 45, "Corte + barba": 30, "Barba completa": 15, "Pezinho": 10}


def email_name(name: str) -> str:
    """ "João Pedro Silva" vira "joao.pedro.silva"."""
    return normalize("NFKD", name).encode("ascii", "ignore").decode().lower().replace(" ", ".")


def history(clinic: Business, services: list[Service], today: date) -> list[object]:
    """Atendimentos dos últimos 30 dias, já com comparecimento ou falta, sempre os mesmos."""
    rng = Random(42)
    tz, duration = ZoneInfo(clinic.timezone), timedelta(minutes=30)
    rows: list[object] = []
    for offset in range(30, 0, -1):
        day = today - timedelta(days=offset)
        for professional in clinic.professionals:
            day_start = datetime.combine(day, time(), tz)
            day_end = day_start + timedelta(days=1)
            for slot in available_slots(
                day, tz, professional.periods_on(day), duration, [], day_start, day_end
            ):
                local = slot.astimezone(tz)
                chance = DEMAND.get(local.hour, 0.3) * BUSY_DAYS.get(day.weekday(), 0.75)
                if rng.random() > chance:
                    continue
                service, name = rng.choice(services), rng.choice(PATIENTS)
                visit = Booking(
                    id=uuid4(),
                    business_id=clinic.id,
                    professional_id=professional.id,
                    service_id=service.id,
                    starts_at=slot,
                    ends_at=slot + duration,
                    customer_name=name,
                    customer_email=f"{email_name(name)}@example.com",
                    status="no_show" if rng.random() < NO_SHOW_RATE else "completed",
                )
                rows += [
                    visit,
                    booking_created(visit, clinic, professional, service),
                    booking_outcome(visit),
                ]
    return rows


def clinic_rows(clinic: Business, now: datetime) -> list[object]:
    dentist = next(p for p in clinic.professionals if p.name == "Dra. Fernanda Lima")
    # Avaliação (gratuita) e Manutenção de aparelho (paga), ambas de 30 minutos, alternadas.
    services = [s for s in clinic.services if s.duration_minutes == 30]
    tz, duration = ZoneInfo(clinic.timezone), timedelta(minutes=30)
    day = now.astimezone(tz).date() + timedelta(days=1)
    while not dentist.periods_on(day):
        day += timedelta(days=1)
    day_end = datetime.combine(day + timedelta(days=1), time(), tz)
    slots = available_slots(day, tz, dentist.periods_on(day), duration, [], now, day_end)
    rows: list[object] = []
    visits = zip(slots, PATIENTS, cycle(services), strict=False)
    for number, (slot, name, service) in enumerate(visits, 1):
        booking = Booking(
            id=uuid4(),
            business_id=clinic.id,
            professional_id=dentist.id,
            service_id=service.id,
            starts_at=slot,
            ends_at=slot + duration,
            customer_name=name,
            customer_email=f"paciente{number}@example.com",
        )
        rows += [booking, booking_created(booking, clinic, dentist, service)]
    return rows + history(clinic, services, now.astimezone(tz).date())


def barbershop_rows(shop: Business, now: datetime) -> list[object]:
    rng = Random(7)
    tz = ZoneInfo(shop.timezone)
    today = now.astimezone(tz).date()
    rafael = next(p for p in shop.professionals if p.name == "Rafael Costa")
    diego = next(p for p in shop.professionals if p.name == "Diego Almeida")
    services = [s for s in shop.services if s.name in SERVICE_MIX]
    weights = [SERVICE_MIX[s.name] for s in services]
    quickest = min(services, key=lambda s: s.duration_minutes)
    haircut = next(s for s in services if s.name == "Corte masculino")

    def at(day: date, hour: int, minute: int = 0) -> datetime:
        return datetime.combine(day, time(hour, minute), tz)

    def lunch(day: date, barber: Professional) -> list[tuple[datetime, datetime]]:
        # O Diego trabalha das 10h às 20h direto e almoça das 12h30 às 13h30.
        return [(at(day, 12, 30), at(day, 13, 30))] if barber is diego else []

    def working_days(barber: Professional) -> list[date]:
        days = (today + timedelta(days=offset) for offset in range(1, 14))
        return [day for day in days if barber.periods_on(day)]

    def appointments(
        day: date,
        barber: Professional,
        busy: list[tuple[datetime, datetime]],
        fill: float,
        full: bool = False,
    ) -> list[tuple[datetime, Service]]:
        """Horários marcados no dia, um depois do outro; no dia lotado, todos."""
        periods, earliest = barber.periods_on(day), at(day, 0)
        latest = earliest + timedelta(days=1)
        if day == today:
            earliest = now
        fits = {
            s.id: available_slots(
                day, tz, periods, timedelta(minutes=s.duration_minutes), busy, earliest, latest
            )
            for s in services
        }
        taken: list[tuple[datetime, Service]] = []
        free_at = earliest
        for slot in available_slots(day, tz, periods, SLOT_STEP, busy, earliest, latest):
            if slot < free_at or (not full and rng.random() > fill * demand(slot)):
                continue
            service = rng.choices(services, weights)[0]
            if slot not in fits[service.id]:
                service = quickest
            taken.append((slot, service))
            free_at = slot + timedelta(minutes=service.duration_minutes)
        return taken

    def demand(slot: datetime) -> float:
        local = slot.astimezone(tz)
        chance = BARBER_DEMAND.get(local.hour, 0.3) * BARBER_DAYS.get(local.weekday(), 0.75)
        return max(chance, 0.65) if local.weekday() == 5 else chance

    rows: list[object] = []

    def book(
        barber: Professional,
        service: Service,
        slot: datetime,
        name: str,
        phone: str | None = None,
        booking_id: UUID | None = None,
    ) -> Booking:
        booking = Booking(
            id=booking_id or uuid4(),
            business_id=shop.id,
            professional_id=barber.id,
            service_id=service.id,
            starts_at=slot,
            ends_at=slot + timedelta(minutes=service.duration_minutes),
            customer_name=name,
            customer_email=f"{email_name(name)}@example.com",
            customer_phone=phone,
        )
        rows.extend([booking, booking_created(booking, shop, barber, service)])
        return booking

    def cancel(booking: Booking) -> None:
        booking.status = "cancelled"
        rows.append(booking_cancelled(booking))

    def customer() -> str:
        return rng.choices(CUSTOMERS, CUSTOMER_WEIGHTS)[0]

    outcomes: Counter[str] = Counter()
    for offset in range(30, 0, -1):
        day = today - timedelta(days=offset)
        for barber in (rafael, diego):
            for slot, service in appointments(day, barber, lunch(day, barber), 1.0):
                name = customer()
                # Celular fictício só no histórico: nenhum lembrete futuro vai para esses números.
                visit = book(barber, service, slot, name, f"+5544998{CUSTOMERS.index(name):06d}")
                # Faltas perto de 10%: quem costuma faltar falta mais, e o total não passa do teto.
                under_cap = outcomes["no_show"] < 0.1 * (outcomes.total() + 1)
                missed = under_cap and rng.random() < (0.4 if name in FLAKY else 0.15)
                visit.status = "no_show" if missed else "completed"
                outcomes[visit.status] += 1
                rows.append(booking_outcome(visit))

    full_day = working_days(diego)[0]
    recovered_day = working_days(rafael)[1]
    day_off = next(d for d in working_days(rafael) if d > recovered_day and d.weekday() < 5)
    recovered_slot = at(recovered_day, 18)
    rows.append(
        TimeBlock(
            id=uuid4(),
            business_id=shop.id,
            professional_id=rafael.id,
            starts_at=at(day_off, 0),
            ends_at=at(day_off + timedelta(days=1), 0),
            reason="Folga",
        )
    )
    for offset in range(14):
        day = today + timedelta(days=offset)
        if diego.periods_on(day):
            start, end = lunch(day, diego)[0]
            rows.append(
                TimeBlock(
                    id=uuid4(),
                    business_id=shop.id,
                    professional_id=diego.id,
                    starts_at=start,
                    ends_at=end,
                    reason="Almoço",
                )
            )
        for barber in (rafael, diego):
            if (day, barber) == (day_off, rafael):
                continue
            busy = lunch(day, barber)
            if (day, barber) == (recovered_day, rafael):
                busy.append((recovered_slot, recovered_slot + timedelta(minutes=30)))
            full = (day, barber) == (full_day, diego)
            taken = appointments(day, barber, busy, max(0.25, 0.85 - 0.05 * offset), full)
            for number, (slot, service) in enumerate(taken):
                booking_id = FULL_DAY_BOOKING_ID if full and number == 0 else None
                booking = book(barber, service, slot, customer(), booking_id=booking_id)
                if not full and rng.random() < 0.05:
                    cancel(booking)

    # Alguém desmarcou, a lista de espera ofereceu a vaga e a pessoa confirmou (seed do Waitlist).
    cancel(book(rafael, haircut, recovered_slot, CUSTOMERS[0]))
    book(rafael, haircut, recovered_slot, WAITLISTED, booking_id=RECOVERED_BOOKING_ID)
    return rows


async def seed(session: AsyncSession, clinic: Business, shop: Business, now: datetime) -> None:
    """Cada estabelecimento é semeado uma vez só: com agendamentos, fica como está."""
    for business, rows in ((clinic, clinic_rows), (shop, barbershop_rows)):
        has_bookings = select(Booking.id).where(Booking.business_id == business.id).limit(1)
        if await session.scalar(has_bookings) is None:
            session.add_all(rows(business, now))
    await session.commit()


async def main() -> None:
    catalog = CatalogClient(httpx.AsyncClient(base_url=CATALOG_URL, timeout=5))
    clinic = await catalog.get_business(CLINIC_ID)
    shop = await catalog.get_business(BARBERSHOP_ID)
    assert clinic and shop, "rode o seed do catálogo antes"
    engine = create_async_engine(DATABASE_URL)
    async with async_sessionmaker(engine)() as session:
        await seed(session, clinic, shop, datetime.now(UTC))
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
