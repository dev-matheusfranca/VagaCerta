from datetime import date, time
from time import monotonic
from uuid import UUID

import httpx
from pydantic import BaseModel


class WorkingHours(BaseModel):
    weekday: int
    start: time
    end: time


class Professional(BaseModel):
    id: UUID
    name: str
    working_hours: list[WorkingHours]

    def periods_on(self, day: date) -> list[tuple[time, time]]:
        return [(h.start, h.end) for h in self.working_hours if h.weekday == day.weekday()]


class Service(BaseModel):
    id: UUID
    name: str
    duration_minutes: int
    price_cents: int


class Business(BaseModel):
    id: UUID
    name: str
    address: str
    timezone: str
    professionals: list[Professional]
    services: list[Service]
    email: str = ""
    phone: str = ""
    active: bool = True
    min_advance_minutes: int = 60
    max_advance_days: int = 60
    cancel_deadline_hours: int = 2
    buffer_minutes: int = 0


class CatalogClient:
    # Lido em toda consulta de disponibilidade e quase nunca muda (ADR 0007). Uma mudança de
    # expediente leva até CACHE_SECONDS para aparecer.
    CACHE_SECONDS = 30

    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http
        self._cache: dict[UUID, tuple[float, Business | None]] = {}

    async def get_business(self, business_id: UUID) -> Business | None:
        expires_at, business = self._cache.get(business_id, (0.0, None))
        if monotonic() < expires_at:
            return business
        try:
            response = await self._http.get(f"/businesses/{business_id}")
            if response.status_code == 404:
                business = None
            else:
                response.raise_for_status()
                business = Business.model_validate_json(response.content)
        except httpx.HTTPError:
            # Com o catálogo fora do ar, um dado vencido é melhor do que nenhum.
            if business_id in self._cache:
                return self._cache[business_id][1]
            raise
        self._cache[business_id] = (monotonic() + self.CACHE_SECONDS, business)
        return business
