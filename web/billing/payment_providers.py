"""Server-owned adapter registry. Never dynamically import a customer-supplied name."""
from typing import Protocol, Mapping, Any
from decimal import Decimal
from django.core.exceptions import ValidationError
from .nowpayments import NowPaymentsAdapter


class PaymentProvider(Protocol):
    code: str
    label: str
    checkout_hosts: tuple[str, ...]

    def configuration(self) -> tuple[str,str]: ...
    def identifier(self,value: Any) -> str: ...
    def prepare_payment(self, requested: str, currency: str, environment: str) -> tuple[str, Decimal]: ...
    def create_invoice(self,item,invoice,origin: str) -> tuple[str,str]: ...
    def fetch_receipt(self,item,payment_id: str) -> Mapping[str,Any]:
        """Normalized IDs/order UUID, fiat price/currency, crypto expected/paid
        amount/currency, status and optional completion timestamp. Only finished
        means fully paid; unfamiliar states must fail closed. Common service
        validates all fields independently of the callback body."""
        ...
    def notification_reference(self,raw: bytes,headers) -> tuple[str,str]:
        """Authenticate raw provider bytes before returning order/payment IDs."""
        ...


PROVIDERS: dict[str,PaymentProvider]={'nowpayments':NowPaymentsAdapter()}


def get_provider(code):
    if code not in PROVIDERS:
        raise ValidationError('This payment provider is not available. Please contact the administrator.')
    return PROVIDERS[code]
