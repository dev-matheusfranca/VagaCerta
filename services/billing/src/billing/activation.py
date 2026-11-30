from calendar import monthrange
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from billing.catalog_client import CatalogClient
from billing.models import Subscription

TRIAL = timedelta(days=14)
GRACE = timedelta(days=3)


def next_month(day: date) -> date:
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return day.replace(year=year, month=month, day=min(day.day, monthrange(year, month)[1]))


def entitled(subscription: Subscription, now: datetime) -> bool:
    """Se o estabelecimento deve ficar no ar."""
    paid_until = subscription.next_due_date or date.min
    match subscription.status:
        case "active":
            return True
        case "trialing":
            return now < subscription.trial_ends_at
        case "past_due":
            return now.date() <= paid_until + GRACE
        case "canceled":
            # Quem cancela usa até o fim do teste ou do mês já pago.
            return now < subscription.trial_ends_at or now.date() < paid_until
    return False


async def sync_activation(session: AsyncSession, catalog: CatalogClient, now: datetime) -> None:
    for subscription in await session.scalars(select(Subscription)):
        if subscription.status == "trialing" and now >= subscription.trial_ends_at:
            subscription.status = "expired"
        active = entitled(subscription, now)
        if active != subscription.business_active:
            await catalog.set_active(subscription.business_id, active)
            subscription.business_active = active
        await session.commit()
