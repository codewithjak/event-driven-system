from datetime import datetime, timezone
from pydantic import BaseModel, Field, TypeAdapter
from uuid import UUID, uuid4
from typing import Literal, Annotated
from orderflow.events import OrderPlaced, PaymentAuthorized, PaymentFailed, InventoryReserved, InventoryReservationFailed, OrderConfirmed, OrderCancelled, PaymentRefunded


class EnvelopeBase(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1
    correlation_id: str

class OrderPlacedEnvelope(EnvelopeBase):
    event_type: Literal["order.placed"] = "order.placed"
    payload: OrderPlaced


class PaymentAuthorizedEnvelope(EnvelopeBase):
    event_type: Literal["payment.authorized"] = "payment.authorized"
    payload: PaymentAuthorized

class PaymentFailedEnvelope(EnvelopeBase):
    event_type: Literal["payment.failed"] = "payment.failed"
    payload: PaymentFailed

class InventoryReservedEnvelope(EnvelopeBase):
    event_type: Literal["inventory.reserved"] = "inventory.reserved"
    payload: InventoryReserved

class InventoryReservationFailedEnvelope(EnvelopeBase):
    event_type: Literal["inventory.reservation.failed"] = "inventory.reservation.failed"
    payload: InventoryReservationFailed

class OrderConfirmedEnvelope(EnvelopeBase):
    event_type: Literal["order.confirmed"] = "order.confirmed"
    payload: OrderConfirmed

class OrderCancelledEnvelope(EnvelopeBase):
    event_type: Literal["order.cancelled"] = "order.cancelled"
    payload: OrderCancelled

class PaymentRefundedEnvelope(EnvelopeBase):
    event_type: Literal["payment.refunded"] = "payment.refunded"
    payload: PaymentRefunded

envelope_adapter = TypeAdapter(
    Annotated[OrderPlacedEnvelope | PaymentAuthorizedEnvelope 
    | PaymentFailedEnvelope | InventoryReservedEnvelope | InventoryReservationFailedEnvelope | OrderConfirmedEnvelope 
    | OrderCancelledEnvelope | PaymentRefundedEnvelope, Field(discriminator="event_type")])
