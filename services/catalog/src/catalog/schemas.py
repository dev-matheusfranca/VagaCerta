from datetime import time
from typing import Annotated, Self
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class WorkingHours(Schema):
    weekday: int = Field(ge=0, le=6)
    start: time
    end: time

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.start >= self.end:
            raise ValueError("O início do expediente deve ser antes do fim")
        return self


class ProfessionalIn(Schema):
    name: str = Field(min_length=2, max_length=120)
    specialty: str = Field(max_length=80)
    working_hours: list[WorkingHours]


class Professional(ProfessionalIn):
    id: UUID
    photo_url: str | None


class ServiceIn(Schema):
    name: str = Field(min_length=2, max_length=120)
    duration_minutes: int = Field(gt=0, le=480)
    price_cents: int = Field(ge=0)


class Service(ServiceIn):
    id: UUID


def check_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Fuso horário desconhecido") from None
    return value


Timezone = Annotated[str, AfterValidator(check_timezone)]
Slug = Annotated[str, Field(pattern=r"^[a-z0-9-]{3,60}$")]
# Vazio desliga os avisos ao dono.
Email = Annotated[str, Field(max_length=254, pattern=r"^([^@\s]+@[^@\s]+\.[^@\s]+)?$")]


class BusinessIn(Schema):
    name: str = Field(min_length=2, max_length=120)
    category: str = Field(max_length=40)
    description: str = Field(max_length=500)
    address: str = Field(max_length=200)
    timezone: Timezone = "America/Sao_Paulo"
    slug: Slug | None = None
    phone: str = Field("", max_length=20)
    email: Email = ""
    min_advance_minutes: int = Field(60, ge=0)
    max_advance_days: int = Field(60, ge=1, le=365)
    cancel_deadline_hours: int = Field(2, ge=0)
    buffer_minutes: int = Field(0, ge=0, le=120)


class BusinessPatch(Schema):
    name: str | None = Field(None, min_length=2, max_length=120)
    category: str | None = Field(None, max_length=40)
    description: str | None = Field(None, max_length=500)
    address: str | None = Field(None, max_length=200)
    timezone: Timezone | None = None
    slug: Slug | None = None
    phone: str | None = Field(None, max_length=20)
    email: Email | None = None
    min_advance_minutes: int | None = Field(None, ge=0)
    max_advance_days: int | None = Field(None, ge=1, le=365)
    cancel_deadline_hours: int | None = Field(None, ge=0)
    buffer_minutes: int | None = Field(None, ge=0, le=120)


class Activation(Schema):
    active: bool


class Business(BusinessIn):
    id: UUID
    slug: str
    active: bool
    logo_url: str | None


class BusinessDetail(Business):
    professionals: list[Professional]
    services: list[Service]
