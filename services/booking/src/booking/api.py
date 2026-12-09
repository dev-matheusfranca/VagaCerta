from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from opentelemetry import metrics
from sqlalchemy import (
    ARRAY,
    ColumnElement,
    RowMapping,
    Select,
    String,
    and_,
    func,
    or_,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from booking import events, models, schemas
from booking.catalog_client import Business, CatalogClient, Professional, Service
from booking.domain import available_slots
from vagacerta_auth import Claims, require_role

router = APIRouter()
BOOKINGS = metrics.get_meter("booking").create_counter(
    "vagacerta.bookings", unit="{booking}", description="Agendamentos criados e cancelados"
)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


def get_catalog(request: Request) -> CatalogClient:
    return request.app.state.catalog  # type: ignore[no-any-return]


Session = Annotated[AsyncSession, Depends(get_session)]
Catalog = Annotated[CatalogClient, Depends(get_catalog)]
Owner = Annotated[Claims, Depends(require_role("owner"))]
WaitlistService = Depends(require_role("booking-holds"))


async def load_schedule(
    catalog: CatalogClient, business_id: UUID, professional_id: UUID, service_id: UUID
) -> tuple[Business, Professional, Service]:
    business = await catalog.get_business(business_id)
    if business:
        professional = next((p for p in business.professionals if p.id == professional_id), None)
        service = next((s for s in business.services if s.id == service_id), None)
        if professional and service:
            return business, professional, service
    raise HTTPException(404, "Estabelecimento, profissional ou serviço não encontrado")


async def get_booking_or_404(
    session: AsyncSession, booking_id: UUID, **kwargs: Any
) -> models.Booking:
    booking = await session.get(models.Booking, booking_id, **kwargs)
    if booking is None:
        raise HTTPException(404, "Agendamento não encontrado")
    return booking


def check_owner(claims: Claims, business_id: UUID) -> None:
    # Cada dono pertence, no Keycloak, ao grupo com o id do seu estabelecimento.
    if str(business_id) not in claims.get("businesses", []):
        raise HTTPException(403, "Você não tem acesso a este estabelecimento")


async def get_business_or_404(catalog: CatalogClient, business_id: UUID) -> Business:
    business = await catalog.get_business(business_id)
    if business is None:
        raise HTTPException(404, "Estabelecimento não encontrado")
    return business


def occupies_slot(now: datetime) -> ColumnElement[bool]:
    return or_(
        models.Booking.status == "confirmed",
        and_(models.Booking.status == "held", models.Booking.hold_expires_at > now),
    )


def overlapping_bookings(
    professional_id: UUID, start: datetime, end: datetime, now: datetime
) -> Select[datetime, datetime]:
    return select(models.Booking.starts_at, models.Booking.ends_at).where(
        models.Booking.professional_id == professional_id,
        occupies_slot(now),
        models.Booking.starts_at < end,
        models.Booking.ends_at > start,
    )


def overlapping_blocks(
    business_id: UUID, professional_id: UUID, start: datetime, end: datetime
) -> Select[datetime, datetime]:
    return select(models.TimeBlock.starts_at, models.TimeBlock.ends_at).where(
        models.TimeBlock.business_id == business_id,
        or_(
            models.TimeBlock.professional_id == professional_id,
            models.TimeBlock.professional_id.is_(None),
        ),
        models.TimeBlock.starts_at < end,
        models.TimeBlock.ends_at > start,
    )


@router.get("/availability", response_model=schemas.Availability)
async def get_availability(
    business_id: UUID,
    professional_id: UUID,
    service_id: UUID,
    date: date,
    session: Session,
    catalog: Catalog,
) -> dict[str, list[datetime]]:
    business, professional, service = await load_schedule(
        catalog, business_id, professional_id, service_id
    )
    if not business.active:
        return {"slots": []}
    tz = ZoneInfo(business.timezone)
    day_start = datetime.combine(date, time(), tz)
    day_end = day_start + timedelta(days=1)
    now = datetime.now(UTC)
    # O intervalo entre atendimentos ocupa a agenda antes e depois de cada agendamento.
    buffer = timedelta(minutes=business.buffer_minutes)
    bookings = await session.execute(
        overlapping_bookings(professional_id, day_start - buffer, day_end + buffer, now)
    )
    blocks = await session.execute(
        overlapping_blocks(business_id, professional_id, day_start, day_end)
    )
    busy = [(s - buffer, e + buffer) for s, e in bookings] + [(s, e) for s, e in blocks]
    slots = available_slots(
        date,
        tz,
        professional.periods_on(date),
        timedelta(minutes=service.duration_minutes),
        busy,
        now + timedelta(minutes=business.min_advance_minutes),
        now + timedelta(days=business.max_advance_days),
    )
    return {"slots": slots}


async def check_slot(
    session: AsyncSession,
    catalog: CatalogClient,
    business_id: UUID,
    professional_id: UUID,
    service_id: UUID,
    starts_at: datetime,
    *,
    by_owner: bool = False,
    booking_id: UUID | None = None,
) -> tuple[Business, Professional, Service, datetime]:
    """Confere se o horário pode ser ocupado e trava a agenda do profissional até o commit.

    O dono encaixa sem as regras de antecedência e janela; expediente e conflito valem sempre.
    """
    business, professional, service = await load_schedule(
        catalog, business_id, professional_id, service_id
    )
    if not business.active:
        raise HTTPException(422, "Este estabelecimento não está recebendo agendamentos no momento")
    now = datetime.now(UTC)
    earliest = now + timedelta(minutes=business.min_advance_minutes)
    latest = now + timedelta(days=business.max_advance_days)
    if not by_owner and not earliest <= starts_at <= latest:
        raise HTTPException(
            422,
            f"Agende com pelo menos {business.min_advance_minutes} minutos de antecedência e "
            f"até {business.max_advance_days} dias à frente",
        )
    tz = ZoneInfo(business.timezone)
    day = starts_at.astimezone(tz).date()
    duration = timedelta(minutes=service.duration_minutes)
    open_slots = available_slots(
        day, tz, professional.periods_on(day), duration, [], now, starts_at
    )
    if starts_at not in open_slots:
        raise HTTPException(422, "Horário fora do expediente do profissional ou já passou")

    # Inserções simultâneas na exclusion constraint podem entrar em deadlock no PostgreSQL. Um lock
    # por profissional, liberado no commit, põe na fila as tentativas de agendar com a mesma pessoa.
    await session.execute(
        select(func.pg_advisory_xact_lock(func.hashtextextended(str(professional_id), 0)))
    )
    # Reservas vencidas não podem continuar bloqueando o horário na constraint do banco.
    await session.execute(
        update(models.Booking)
        .where(models.Booking.status == "held", models.Booking.hold_expires_at <= func.now())
        .values(status="released")
    )
    ends_at = starts_at + duration
    if await session.scalar(
        select(overlapping_blocks(business_id, professional_id, starts_at, ends_at).exists())
    ):
        raise HTTPException(409, "Esse horário está bloqueado na agenda")
    # A exclusion constraint não conhece o intervalo entre atendimentos; o lock acima garante
    # que esta checagem não corre com outra no mesmo profissional.
    buffer = timedelta(minutes=business.buffer_minutes)
    taken = overlapping_bookings(professional_id, starts_at - buffer, ends_at + buffer, now)
    if await session.scalar(select(taken.where(models.Booking.id != booking_id).exists())):
        raise HTTPException(409, "Esse horário já está ocupado")
    return business, professional, service, ends_at


async def reserve(
    data: schemas.ManualBookingIn,
    business_id: UUID,
    session: AsyncSession,
    catalog: CatalogClient,
    *,
    by_owner: bool = False,
    **fields: Any,
) -> tuple[models.Booking, Business, Professional, Service]:
    business, professional, service, ends_at = await check_slot(
        session,
        catalog,
        business_id,
        data.professional_id,
        data.service_id,
        data.starts_at,
        by_owner=by_owner,
    )
    booking = models.Booking(
        id=uuid4(),
        business_id=business_id,
        **data.model_dump(exclude={"business_id", "hold_minutes"}),
        ends_at=ends_at,
        **fields,
    )
    return booking, business, professional, service


async def commit_or_conflict(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(409, "Esse horário acabou de ser reservado por outra pessoa") from None


@router.post("/bookings", response_model=schemas.Booking, status_code=201)
async def create_booking(
    data: schemas.BookingIn, session: Session, catalog: Catalog
) -> models.Booking:
    booking, business, professional, service = await reserve(
        data, data.business_id, session, catalog
    )
    session.add_all([booking, events.booking_created(booking, business, professional, service)])
    await commit_or_conflict(session)
    BOOKINGS.add(1, {"event": "created", "source": "site"})
    return booking


@router.post("/businesses/{business_id}/bookings", response_model=schemas.Booking, status_code=201)
async def create_manual_booking(
    business_id: UUID,
    data: schemas.ManualBookingIn,
    session: Session,
    catalog: Catalog,
    claims: Owner,
) -> models.Booking:
    check_owner(claims, business_id)
    booking, business, professional, service = await reserve(
        data, business_id, session, catalog, by_owner=True
    )
    session.add_all(
        [booking, events.booking_created(booking, business, professional, service, by_owner=True)]
    )
    await commit_or_conflict(session)
    BOOKINGS.add(1, {"event": "created", "source": "manual"})
    return booking


@router.post(
    "/holds", response_model=schemas.Booking, status_code=201, dependencies=[WaitlistService]
)
async def create_hold(data: schemas.HoldIn, session: Session, catalog: Catalog) -> models.Booking:
    booking, *_ = await reserve(
        data,
        data.business_id,
        session,
        catalog,
        status="held",
        hold_expires_at=datetime.now(UTC) + timedelta(minutes=data.hold_minutes),
    )
    session.add(booking)
    await commit_or_conflict(session)
    return booking


@router.get("/bookings/{booking_id}", response_model=schemas.Booking)
async def get_booking(booking_id: UUID, session: Session) -> models.Booking:
    return await get_booking_or_404(session, booking_id)


@router.post(
    "/bookings/{booking_id}/confirm", response_model=schemas.Booking, dependencies=[WaitlistService]
)
async def confirm_booking(booking_id: UUID, session: Session, catalog: Catalog) -> models.Booking:
    booking = await get_booking_or_404(session, booking_id, with_for_update=True)
    if booking.status == "confirmed":
        return booking
    if booking.status != "held" or booking.hold_expires_at <= datetime.now(UTC):  # type: ignore[operator]
        raise HTTPException(409, "A reserva expirou")
    business, professional, service = await load_schedule(
        catalog, booking.business_id, booking.professional_id, booking.service_id
    )
    booking.status, booking.hold_expires_at = "confirmed", None
    session.add(events.booking_created(booking, business, professional, service))
    await session.commit()
    BOOKINGS.add(1, {"event": "created", "source": "waitlist"})
    return booking


@router.post(
    "/bookings/{booking_id}/release", response_model=schemas.Booking, dependencies=[WaitlistService]
)
async def release_booking(booking_id: UUID, session: Session) -> models.Booking:
    booking = await get_booking_or_404(session, booking_id, with_for_update=True)
    if booking.status not in ("held", "released"):
        raise HTTPException(409, "Só reservas temporárias podem ser liberadas")
    booking.status = "released"
    await session.commit()
    return booking


def check_deadline(booking: models.Booking, deadline_hours: int, action: str) -> None:
    if booking.starts_at <= datetime.now(UTC):
        raise HTTPException(409, f"Não é possível {action} um atendimento que já começou")
    if booking.starts_at - datetime.now(UTC) < timedelta(hours=deadline_hours):
        raise HTTPException(
            409,
            f"Pelo site, só é possível {action} até {deadline_hours} horas antes do horário. "
            "Fale com o estabelecimento.",
        )


async def cancel(
    session: AsyncSession, booking: models.Booking, deadline_hours: int, by_owner: bool = False
) -> None:
    if booking.status == "cancelled":
        return
    if booking.status != "confirmed":
        raise HTTPException(409, "Só agendamentos confirmados podem ser cancelados")
    check_deadline(booking, deadline_hours, "cancelar")
    booking.status = "cancelled"
    session.add(events.booking_cancelled(booking, by_owner))
    await session.commit()
    BOOKINGS.add(1, {"event": "cancelled"})


@router.post("/bookings/{booking_id}/cancel", response_model=schemas.Booking)
async def cancel_booking(booking_id: UUID, session: Session, catalog: Catalog) -> models.Booking:
    booking = await get_booking_or_404(session, booking_id, with_for_update=True)
    business = await get_business_or_404(catalog, booking.business_id)
    await cancel(session, booking, business.cancel_deadline_hours)
    return booking


@router.post("/bookings/{booking_id}/cancel-by-owner", response_model=schemas.Booking)
async def cancel_booking_by_owner(
    booking_id: UUID, session: Session, claims: Owner
) -> models.Booking:
    booking = await get_booking_or_404(session, booking_id, with_for_update=True)
    check_owner(claims, booking.business_id)
    await cancel(session, booking, deadline_hours=0, by_owner=True)
    return booking


@router.post("/bookings/{booking_id}/outcome", response_model=schemas.Booking)
async def record_outcome(
    booking_id: UUID, data: schemas.OutcomeIn, session: Session, claims: Owner
) -> models.Booking:
    booking = await get_booking_or_404(session, booking_id, with_for_update=True)
    check_owner(claims, booking.business_id)
    if booking.status == data.outcome:
        return booking
    if booking.status != "confirmed":
        raise HTTPException(409, "Só agendamentos confirmados recebem comparecimento ou falta")
    if booking.starts_at > datetime.now(UTC):
        raise HTTPException(409, "O atendimento ainda não começou")
    booking.status = data.outcome
    session.add(events.booking_outcome(booking))
    await session.commit()
    BOOKINGS.add(1, {"event": data.outcome})
    return booking


@router.get("/businesses/{business_id}/agenda", response_model=list[schemas.Booking])
async def get_agenda(
    business_id: UUID, date: date, session: Session, catalog: Catalog, claims: Owner
) -> Sequence[models.Booking]:
    check_owner(claims, business_id)
    business = await get_business_or_404(catalog, business_id)
    day_start = datetime.combine(date, time(), ZoneInfo(business.timezone))
    bookings = await session.scalars(
        select(models.Booking)
        .where(
            models.Booking.business_id == business_id,
            or_(
                occupies_slot(datetime.now(UTC)),
                models.Booking.status.in_(("completed", "no_show")),
            ),
            models.Booking.starts_at >= day_start,
            models.Booking.starts_at < day_start + timedelta(days=1),
        )
        .order_by(models.Booking.starts_at)
    )
    return bookings.all()


async def reschedule(
    session: AsyncSession,
    catalog: CatalogClient,
    booking: models.Booking,
    professional_id: UUID,
    starts_at: datetime,
    *,
    by_owner: bool = False,
) -> None:
    if booking.status != "confirmed":
        raise HTTPException(409, "Só agendamentos confirmados podem ser remarcados")
    if not by_owner:
        business = await get_business_or_404(catalog, booking.business_id)
        check_deadline(booking, business.cancel_deadline_hours, "remarcar")
    previous_professional_id, previous_starts_at = booking.professional_id, booking.starts_at
    business, professional, service, ends_at = await check_slot(
        session,
        catalog,
        booking.business_id,
        professional_id,
        booking.service_id,
        starts_at,
        by_owner=by_owner,
        booking_id=booking.id,
    )
    booking.professional_id, booking.starts_at, booking.ends_at = (
        professional_id,
        starts_at,
        ends_at,
    )
    session.add(
        events.booking_rescheduled(
            booking,
            business,
            professional,
            service,
            previous_professional_id,
            previous_starts_at,
            by_owner=by_owner,
        )
    )
    await commit_or_conflict(session)
    BOOKINGS.add(1, {"event": "rescheduled"})


@router.post("/bookings/{booking_id}/reschedule", response_model=schemas.Booking)
async def reschedule_booking(
    booking_id: UUID,
    data: schemas.RescheduleIn,
    session: Session,
    catalog: Catalog,
    claims: Owner,
) -> models.Booking:
    booking = await get_booking_or_404(session, booking_id, with_for_update=True)
    check_owner(claims, booking.business_id)
    professional_id = data.professional_id or booking.professional_id
    await reschedule(session, catalog, booking, professional_id, data.starts_at, by_owner=True)
    return booking


@router.post("/bookings/{booking_id}/reschedule-by-customer", response_model=schemas.Booking)
async def reschedule_booking_by_customer(
    booking_id: UUID, data: schemas.CustomerRescheduleIn, session: Session, catalog: Catalog
) -> models.Booking:
    booking = await get_booking_or_404(session, booking_id, with_for_update=True)
    await reschedule(session, catalog, booking, booking.professional_id, data.starts_at)
    return booking


@router.post("/businesses/{business_id}/blocks", response_model=schemas.Block, status_code=201)
async def create_block(
    business_id: UUID, data: schemas.BlockIn, session: Session, claims: Owner
) -> models.TimeBlock:
    check_owner(claims, business_id)
    if data.ends_at <= data.starts_at:
        raise HTTPException(422, "O fim do bloqueio precisa ser depois do início")
    block = models.TimeBlock(id=uuid4(), business_id=business_id, **data.model_dump())
    session.add(block)
    await session.commit()
    return block


@router.get("/businesses/{business_id}/blocks", response_model=list[schemas.Block])
async def list_blocks(
    business_id: UUID, date: date, session: Session, catalog: Catalog, claims: Owner
) -> Sequence[models.TimeBlock]:
    check_owner(claims, business_id)
    business = await get_business_or_404(catalog, business_id)
    day_start = datetime.combine(date, time(), ZoneInfo(business.timezone))
    blocks = await session.scalars(
        select(models.TimeBlock)
        .where(
            models.TimeBlock.business_id == business_id,
            models.TimeBlock.starts_at < day_start + timedelta(days=1),
            models.TimeBlock.ends_at > day_start,
        )
        .order_by(models.TimeBlock.starts_at)
    )
    return blocks.all()


@router.delete("/businesses/{business_id}/blocks/{block_id}", status_code=204)
async def delete_block(business_id: UUID, block_id: UUID, session: Session, claims: Owner) -> None:
    check_owner(claims, business_id)
    block = await session.get(models.TimeBlock, block_id)
    if block is None or block.business_id != business_id:
        raise HTTPException(404, "Bloqueio não encontrado")
    await session.delete(block)
    await session.commit()


@router.get("/businesses/{business_id}/customers", response_model=list[schemas.Customer])
async def list_customers(
    business_id: UUID, session: Session, claims: Owner
) -> Sequence[RowMapping]:
    check_owner(claims, business_id)
    booking = models.Booking
    # Sem conta de cliente, a mesma pessoa é reconhecida pelo e-mail ou, no balcão, pelo telefone.
    contact = func.coalesce(func.lower(booking.customer_email), booking.customer_phone)
    last_booking_at = func.max(booking.starts_at)
    rows = await session.execute(
        select(
            func.array_agg(
                aggregate_order_by(booking.customer_name, booking.starts_at.desc()),
                type_=ARRAY(String),
            )[1].label("name"),
            func.max(booking.customer_email).label("email"),
            func.max(booking.customer_phone).label("phone"),
            func.count().label("bookings"),
            func.count().filter(booking.status == "no_show").label("no_shows"),
            last_booking_at.label("last_booking_at"),
        )
        .where(
            booking.business_id == business_id,
            booking.status.in_(("confirmed", "completed", "no_show")),
            contact.is_not(None),
        )
        .group_by(contact)
        .order_by(last_booking_at.desc())
    )
    return rows.mappings().all()


ERASED_NAME = "Cliente removido"
PERSONAL_FIELDS = ("customer_name", "customer_email", "customer_phone")


@router.post("/businesses/{business_id}/customers/erase", status_code=204)
async def erase_customer(
    business_id: UUID, data: schemas.CustomerErasureIn, session: Session, claims: Owner
) -> None:
    """Apaga nome, e-mail e telefone de um cliente a pedido dele (LGPD); a agenda fica anônima."""
    check_owner(claims, business_id)
    booking = models.Booking
    contact = func.coalesce(func.lower(booking.customer_email), booking.customer_phone)
    of_customer = and_(booking.business_id == business_id, contact == data.contact.strip().lower())
    upcoming = await session.scalar(
        select(func.count()).where(
            of_customer,
            booking.status.in_(("confirmed", "held")),
            booking.starts_at > datetime.now(UTC),
        )
    )
    if upcoming:
        raise HTTPException(409, "Cancele os próximos horários do cliente antes de apagar os dados")
    ids = (await session.scalars(select(booking.id).where(of_customer))).all()
    if not ids:
        raise HTTPException(404, "Cliente não encontrado")
    await session.execute(
        update(booking)
        .where(booking.id.in_(ids))
        .values(customer_name=ERASED_NAME, customer_email=None, customer_phone=None)
    )
    # Os eventos guardados na outbox também levam os dados; ficam só com os ids.
    outbox = await session.scalars(
        select(models.OutboxEvent).where(models.OutboxEvent.key.in_([str(i) for i in ids]))
    )
    for event in outbox:
        event_data = {
            k: v for k, v in event.payload.get("data", {}).items() if k not in PERSONAL_FIELDS
        }
        event.payload = {**event.payload, "data": event_data}
    await session.commit()
