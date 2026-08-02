from uuid import uuid4

from orderflow.envelope import envelope_adapter, PaymentAuthorizedEnvelope, PaymentFailedEnvelope
from orderflow.events import PaymentAuthorized, PaymentFailed
from orderflow.idempotency import already_processed
from orderflow.publisher import publish


def handle(env, dynamodb, sns, topic_arn):
    if env.event_type != "order.placed":
        return
    if already_processed(dynamodb, env.event_id):
        print(f"skipping duplicate {env.event_id}")
        return

    payment_id = str(uuid4())

    if env.payload.amount_cents > 10_000:
        print(f"DECLINED {env.payload.amount_cents} cents for {env.payload.order_id}")
        publish(
            PaymentFailedEnvelope(
                correlation_id=env.correlation_id,
                payload=PaymentFailed(
                    payment_id=payment_id,
                    order_id=env.payload.order_id,
                    amount_cents=env.payload.amount_cents,
                    reason="insufficient_funds",
                    customer_id=env.payload.customer_id,
                ),
            ),
            topic_arn,
            client=sns,
        )
        return

    print(f"authorizing {env.payload.amount_cents} cents for {env.payload.order_id}")
    publish(
        PaymentAuthorizedEnvelope(
            correlation_id=env.correlation_id,
            payload=PaymentAuthorized(
                payment_id=payment_id,
                order_id=env.payload.order_id,
                amount_cents=env.payload.amount_cents,
                customer_id=env.payload.customer_id,
            ),
        ),
        topic_arn,
        client=sns,
    )
    print("published payment.authorized")


def poll_once(sqs, queue_url, dynamodb, sns, topic_arn):
    response = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=10,
        WaitTimeSeconds=20,
    )
    for message in response.get("Messages", []):
        env = envelope_adapter.validate_json(message["Body"])
        handle(env, dynamodb, sns, topic_arn)
        sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])


def run(sqs, queue_url, dynamodb, sns, topic_arn):
    while True:
        poll_once(sqs, queue_url, dynamodb, sns, topic_arn)

