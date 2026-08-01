from orderflow.envelope import envelope_adapter
from orderflow.idempotency import already_processed

def handle(env, dynamodb):
    if env.event_type != "order.placed":
        return
    if already_processed(dynamodb, env.event_id):
        print(f"skipping duplicate {env.event_id}")
        return
    print(f"authorizing {env.payload.amount_cents} cents for {env.payload.order_id}")


def poll_once(sqs, queue_url, dynamodb):
    response = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=10,
        WaitTimeSeconds=20,
    )
    for message in response.get("Messages", []):
        env = envelope_adapter.validate_json(message["Body"])
        handle(env, dynamodb)
        sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])


def run(sqs, queue_url, dynamodb):
    while True:
        poll_once(sqs, queue_url, dynamodb)

