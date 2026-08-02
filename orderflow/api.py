import os
from uuid import uuid4

from fastapi import FastAPI, status
from pydantic import BaseModel

from orderflow.aws import client
from orderflow.envelope import OrderPlacedEnvelope
from orderflow.events import OrderPlaced
from orderflow.publisher import publish

TOPIC_NAME = os.environ.get("ORDERFLOW_TOPIC_NAME", "orderflow-events")

app = FastAPI()
sns = client("sns")
topic_arn = sns.create_topic(Name=TOPIC_NAME)["TopicArn"]


class PlaceOrderRequest(BaseModel):
    customer_id: str
    amount_cents: int


@app.post("/orders", status_code=status.HTTP_202_ACCEPTED)
def place_order(request: PlaceOrderRequest):
    order_id = str(uuid4())
    correlation_id = str(uuid4())


    publish(
       OrderPlacedEnvelope(
           correlation_id=correlation_id,
           payload=OrderPlaced(
               order_id=order_id,
               customer_id=request.customer_id,
               amount_cents=request.amount_cents,
           ),
       ),
       topic_arn,
       client=sns,
    )

    return {"order_id": order_id, "correlation_id": correlation_id}
