from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

PlanId = Literal["solo", "equipe"]


class Plan(BaseModel):
    id: PlanId
    name: str
    price_cents: int
    max_professionals: int


PLANS = {
    plan.id: plan
    for plan in (
        Plan(id="solo", name="Solo", price_cents=4900, max_professionals=1),
        Plan(id="equipe", name="Equipe", price_cents=9900, max_professionals=5),
    )
}


class Subscription(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    business_id: UUID
    plan: PlanId
    status: Literal["trialing", "active", "past_due", "canceled", "expired"]
    trial_ends_at: datetime
    next_due_date: date | None
    payment_url: str | None
    plans: list[Plan] = list(PLANS.values())


class PlanIn(BaseModel):
    plan: PlanId


class CheckoutIn(PlanIn):
    billing_type: Literal["PIX", "BOLETO", "CREDIT_CARD", "UNDEFINED"]
    cpf_cnpj: str = Field(pattern=r"^\d{11}$|^\d{14}$")


class AsaasPayment(BaseModel):
    subscription: str | None = None
    due_date: date = Field(alias="dueDate")
    invoice_url: str | None = Field(None, alias="invoiceUrl")


class AsaasEvent(BaseModel):
    id: str
    event: str
    payment: AsaasPayment | None = None
