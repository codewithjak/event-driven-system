from datetime import datetime
from pydantic import BaseModel

class OrderPlaced(BaseModel):
    order_id: str
    customer_id: str
    amount_cents: int
    placed_at: datetime