from orderflow.envelope import envelope_adapter


def handle(env):
    if env.event_type != 'order.placed':
        return
    print(f"authorizing {env.payload.amount_cents} cents for {env.payload.order_id}")


def poll_once(sqs, queue_url):
    response = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=10,
        WaitTimeSeconds=20,
    )
    for message in response.get("Messages", []):
        env = envelope_adapter.validate_json(message["Body"])
        handle(env)
        sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])


def run(sqs, queue_url):
    while True:
        poll_once(sqs, queue_url)
