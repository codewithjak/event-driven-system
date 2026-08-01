from pydantic import BaseModel

class OrderPlaced(BaseModel):
    order_id: str
    customer_id: str
    amount_cents: int

class PaymentAuthorized(BaseModel):
    payment_id: str
    order_id: str
    amount_cents: int
    customer_id: str

class PaymentFailed(BaseModel):
    payment_id: str
    order_id: str
    amount_cents: int
    reason: str
    customer_id: str

class InventoryReserved(BaseModel):
    order_id: str
    inventory_id: str
    customer_id: str

class InventoryReservationFailed(BaseModel):
    order_id: str
    inventory_id: str
    payment_id: str
    customer_id: str
    reason: str
    
class OrderConfirmed(BaseModel):
    order_id: str
    payment_id: str
    inventory_id: str
    customer_id: str

class OrderCancelled(BaseModel):
    order_id: str
    customer_id: str
    inventory_id: str | None = None
    payment_id: str
    reason: str

class PaymentRefunded(BaseModel):
    order_id: str
    customer_id: str
    payment_id: str
    inventory_id: str
    reason: str
