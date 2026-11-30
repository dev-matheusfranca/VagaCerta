import asyncio
import logging
from collections.abc import Coroutine
from functools import partial

import aio_pika
import aiosmtplib
import httpx
from aiokafka import AIOKafkaConsumer
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from notification import mailer, whatsapp
from notification.config import (
    DATABASE_URL,
    KAFKA_BOOTSTRAP_SERVERS,
    RABBITMQ_URL,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USERNAME,
    WHATSAPP_API_URL,
    WHATSAPP_PHONE_NUMBER_ID,
    WHATSAPP_TOKEN,
)
from notification.consumer import consume
from notification.events import TOPICS
from notification.scheduler import run_scheduler


async def main() -> None:
    sessionmaker = async_sessionmaker(create_async_engine(DATABASE_URL), expire_on_commit=False)
    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=10)
    await mailer.declare_queues(channel, mailer.RETRY_DELAYS)
    publish = partial(mailer.publish, channel)
    workers: list[Coroutine[None, None, None]] = [
        mailer.run_worker(
            channel,
            # Na 465 o TLS é implícito; nas outras portas o aiosmtplib faz STARTTLS se o
            # servidor oferecer.
            partial(
                aiosmtplib.send,
                hostname=SMTP_HOST,
                port=SMTP_PORT,
                username=SMTP_USERNAME,
                password=SMTP_PASSWORD,
                use_tls=SMTP_PORT == 465,
            ),
            mailer.RETRY_DELAYS,
        )
    ]
    publish_whatsapp = None
    if WHATSAPP_TOKEN:
        await whatsapp.declare_queues(channel, mailer.RETRY_DELAYS)
        publish_whatsapp = partial(whatsapp.publish, channel)
        client = httpx.AsyncClient(
            base_url=f"{WHATSAPP_API_URL}/{WHATSAPP_PHONE_NUMBER_ID}/",
            headers={
                "Authorization": f"Bearer {WHATSAPP_TOKEN}",
                "Content-Type": "application/json",
            },
        )
        workers.append(
            whatsapp.run_worker(channel, partial(whatsapp.send, client), mailer.RETRY_DELAYS)
        )

    consumer = AIOKafkaConsumer(
        *TOPICS,
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        group_id="notification",
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    await consumer.start()
    try:
        await asyncio.gather(
            consume(consumer, sessionmaker, publish, publish_whatsapp),
            run_scheduler(sessionmaker, publish, publish_whatsapp),
            *workers,
        )
    finally:
        await consumer.stop()
        await connection.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    asyncio.run(main())
