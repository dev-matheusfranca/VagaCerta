"""Assinatura da barbearia de demonstração: teste grátis com cinco dias pela frente."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from billing.config import DATABASE_URL
from billing.models import Subscription

BARBERSHOP_ID = UUID("6384a99a-146a-4b11-8e9b-db99b79e8fd2")


async def main() -> None:
    engine = create_async_engine(DATABASE_URL)
    async with async_sessionmaker(engine)() as session:
        await session.execute(
            insert(Subscription)
            .values(
                business_id=BARBERSHOP_ID,
                plan="equipe",
                status="trialing",
                trial_ends_at=datetime.now(UTC) + timedelta(days=5),
            )
            .on_conflict_do_nothing()
        )
        await session.commit()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
