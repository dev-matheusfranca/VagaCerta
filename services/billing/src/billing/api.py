from collections.abc import AsyncIterator
from datetime import UTC, datetime
from secrets import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from billing import schemas
from billing.activation import TRIAL, next_month
from billing.asaas import AsaasClient
from billing.catalog_client import CatalogClient
from billing.models import ProcessedEvent, Subscription
from vagacerta_auth import Claims, require_role

router = APIRouter()


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


def get_catalog(request: Request) -> CatalogClient:
    return request.app.state.catalog  # type: ignore[no-any-return]


def get_asaas(request: Request) -> AsaasClient:
    if request.app.state.asaas is None:
        raise HTTPException(503, "Pagamentos desligados: configure a ASAAS_API_KEY do Billing")
    return request.app.state.asaas  # type: ignore[no-any-return]


def check_webhook_token(
    request: Request, asaas_access_token: Annotated[str, Header()] = ""
) -> None:
    expected = request.app.state.webhook_token
    if not expected or not compare_digest(asaas_access_token, expected):
        raise HTTPException(401, "Token do webhook inválido")


Session = Annotated[AsyncSession, Depends(get_session)]
Catalog = Annotated[CatalogClient, Depends(get_catalog)]
Asaas = Annotated[AsaasClient, Depends(get_asaas)]
Owner = Annotated[Claims, Depends(require_role("owner"))]


async def owned_subscription(
    session: AsyncSession, claims: Claims, business_id: UUID
) -> Subscription:
    # Cada dono pertence, no Keycloak, ao grupo com o id do seu estabelecimento.
    if str(business_id) not in claims.get("businesses", []):
        raise HTTPException(403, "Você não tem acesso a este estabelecimento")
    # O teste grátis começa na primeira consulta do dono.
    await session.execute(
        insert(Subscription)
        .values(
            business_id=business_id,
            plan="equipe",
            status="trialing",
            trial_ends_at=datetime.now(UTC) + TRIAL,
        )
        .on_conflict_do_nothing()
    )
    await session.commit()
    return await session.get_one(Subscription, business_id)


async def check_plan_fits(catalog: CatalogClient, business_id: UUID, plan: schemas.Plan) -> None:
    count = await catalog.professional_count(business_id)
    if count > plan.max_professionals:
        raise HTTPException(
            409,
            f"O plano {plan.name} vale para até {plan.max_professionals} profissional(is) "
            f"e o estabelecimento tem {count}",
        )


@router.get("/businesses/{business_id}/subscription", response_model=schemas.Subscription)
async def get_subscription(business_id: UUID, session: Session, claims: Owner) -> Subscription:
    return await owned_subscription(session, claims, business_id)


@router.post("/businesses/{business_id}/subscription/checkout", response_model=schemas.Subscription)
async def checkout(
    business_id: UUID,
    data: schemas.CheckoutIn,
    session: Session,
    claims: Owner,
    catalog: Catalog,
    asaas: Asaas,
) -> Subscription:
    subscription = await owned_subscription(session, claims, business_id)
    if subscription.asaas_subscription_id:
        raise HTTPException(409, "A assinatura já existe: pague pelo link ou troque de plano")
    plan = schemas.PLANS[data.plan]
    await check_plan_fits(catalog, business_id, plan)
    if subscription.asaas_customer_id is None:
        subscription.asaas_customer_id = await asaas.create_customer(
            claims.get("name") or claims.get("preferred_username", ""),
            data.cpf_cnpj,
            claims.get("email", ""),
            str(business_id),
        )
        # O Asaas aceita clientes repetidos: guardar já evita criar outro numa nova tentativa.
        await session.commit()
    # A primeira mensalidade vence quando acabar o teste ou o mês já pago.
    today = datetime.now(UTC).date()
    due_date = max(today, subscription.trial_ends_at.date(), subscription.next_due_date or today)
    subscription_id = await asaas.create_subscription(
        subscription.asaas_customer_id,
        data.billing_type,
        plan.price_cents,
        due_date,
        f"VagaCerta {plan.name}",
        str(business_id),
    )
    subscription.payment_url = await asaas.first_payment_url(subscription_id)
    subscription.asaas_subscription_id = subscription_id
    subscription.plan = plan.id
    await session.commit()
    return subscription


@router.put("/businesses/{business_id}/subscription/plan", response_model=schemas.Subscription)
async def change_plan(
    business_id: UUID,
    data: schemas.PlanIn,
    session: Session,
    claims: Owner,
    catalog: Catalog,
    request: Request,
) -> Subscription:
    subscription = await owned_subscription(session, claims, business_id)
    plan = schemas.PLANS[data.plan]
    await check_plan_fits(catalog, business_id, plan)
    if subscription.asaas_subscription_id:
        await get_asaas(request).change_value(
            subscription.asaas_subscription_id, plan.price_cents, f"VagaCerta {plan.name}"
        )
    subscription.plan = plan.id
    await session.commit()
    return subscription


@router.post("/businesses/{business_id}/subscription/cancel", response_model=schemas.Subscription)
async def cancel(
    business_id: UUID, session: Session, claims: Owner, request: Request
) -> Subscription:
    subscription = await owned_subscription(session, claims, business_id)
    if subscription.status == "canceled" and not subscription.asaas_subscription_id:
        raise HTTPException(409, "A assinatura já está cancelada")
    if subscription.asaas_subscription_id:
        await get_asaas(request).cancel(subscription.asaas_subscription_id)
        subscription.asaas_subscription_id = None
    subscription.status = "canceled"
    subscription.payment_url = None
    await session.commit()
    return subscription


@router.post("/asaas/webhook", dependencies=[Depends(check_webhook_token)])
async def asaas_webhook(event: schemas.AsaasEvent, session: Session) -> None:
    payment = event.payment
    if payment is None or payment.subscription is None:
        return
    subscription = await session.scalar(
        select(Subscription).where(Subscription.asaas_subscription_id == payment.subscription)
    )
    if subscription is None:
        return
    # O Asaas entrega cada evento pelo menos uma vez: o id dele garante que só conta uma.
    session.add(ProcessedEvent(id=event.id))
    try:
        await session.flush()
    except IntegrityError:
        return
    match event.event:
        case "PAYMENT_CONFIRMED" | "PAYMENT_RECEIVED":
            subscription.status = "active"
            subscription.next_due_date = next_month(payment.due_date)
            subscription.payment_url = None
        case "PAYMENT_OVERDUE" | "PAYMENT_REFUNDED" | "PAYMENT_CHARGEBACK_REQUESTED":
            subscription.status = "past_due"
            subscription.next_due_date = payment.due_date
            subscription.payment_url = payment.invoice_url
    await session.commit()
