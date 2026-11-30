from datetime import date
from typing import Any

import httpx


class AsaasError(Exception):
    """O Asaas recusou os dados enviados (CPF/CNPJ inválido, por exemplo)."""


class AsaasClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def _send(self, method: str, path: str, **kwargs: Any) -> Any:
        response = await self._http.request(method, path, **kwargs)
        if response.status_code == 400:
            raise AsaasError(response.json()["errors"][0]["description"])
        response.raise_for_status()
        return response.json()

    async def create_customer(self, name: str, cpf_cnpj: str, email: str, reference: str) -> str:
        customer = await self._send(
            "POST",
            "/customers",
            json={
                "name": name,
                "cpfCnpj": cpf_cnpj,
                "email": email,
                "externalReference": reference,
            },
        )
        return str(customer["id"])

    async def create_subscription(
        self,
        customer_id: str,
        billing_type: str,
        value_cents: int,
        due_date: date,
        description: str,
        reference: str,
    ) -> str:
        subscription = await self._send(
            "POST",
            "/subscriptions",
            json={
                "customer": customer_id,
                "billingType": billing_type,
                "value": value_cents / 100,
                "nextDueDate": due_date.isoformat(),
                "cycle": "MONTHLY",
                "description": description,
                "externalReference": reference,
            },
        )
        return str(subscription["id"])

    async def first_payment_url(self, subscription_id: str) -> str:
        payments = await self._send("GET", f"/subscriptions/{subscription_id}/payments")
        return str(payments["data"][0]["invoiceUrl"])

    async def change_value(self, subscription_id: str, value_cents: int, description: str) -> None:
        await self._send(
            "PUT",
            f"/subscriptions/{subscription_id}",
            json={
                "value": value_cents / 100,
                "description": description,
                "updatePendingPayments": True,
            },
        )

    async def cancel(self, subscription_id: str) -> None:
        await self._send("DELETE", f"/subscriptions/{subscription_id}")


def asaas_client(url: str, api_key: str) -> AsaasClient | None:
    if not api_key:
        return None
    return AsaasClient(
        httpx.AsyncClient(
            base_url=url,
            timeout=10,
            headers={"access_token": api_key, "User-Agent": "VagaCerta/1.0"},
        )
    )
