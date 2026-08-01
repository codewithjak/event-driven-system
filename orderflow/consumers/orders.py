from orderflow.envelope import envelope_adapter, OrderCancelledEnvelope
from orderflow.events import OrderCancelled
from orderflow.publisher import publish


def handle(env, sns, topic_arn):
    if env.event_type != "payment.failed":
        return

    print(f"cancelling order {env.payload.order_id}: {env.payload.reason}")
    publish(
        OrderCancelledEnvelope(
            correlation_id=env.correlation_id,
            payload=OrderCancelled(
                order_id=env.payload.order_id,
                customer_id=env.payload.customer_id,
                payment_id=env.payload.payment_id,
                reason=env.payload.reason,
            ),
        ),
        topic_arn,
        client=sns,
    )
    print("published order.cancelled")


def poll_once(sqs, queue_url, sns, topic_arn):
    response = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=10,
        WaitTimeSeconds=20,
    )
    for message in response.get("Messages", []):
        env = envelope_adapter.validate_json(message["Body"])
        handle(env, sns, topic_arn)
        sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])


def run(sqs, queue_url, sns, topic_arn):
    while True:
        poll_once(sqs, queue_url, sns, topic_arn)
