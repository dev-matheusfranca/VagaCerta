import asyncio
import logging
from datetime import UTC, datetime

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from billing.activation import sync_activation
from billing.catalog_client import catalog_client
from billing.config import CHECK_SECONDS, DATABASE_URL

logger = logging.getLogger(__name__)


async def main() -> None:
    sessionmaker = async_sessionmaker(create_async_engine(DATABASE_URL), expire_on_commit=False)
    catalog = catalog_client()
    while True:
        try:
            async with sessionmaker() as session:
                await sync_activation(session, catalog, datetime.now(UTC))
        except httpx.HTTPError:
            # O Catalog fora do ar só adia a mudança: a próxima volta tenta de novo.
            logger.warning("Catalog indisponível ao ativar estabelecimentos", exc_info=True)
        await asyncio.sleep(CHECK_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    asyncio.run(main())
