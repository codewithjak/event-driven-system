import boto3
from moto import mock_aws
import json

@mock_aws
def main():
    sqs = boto3.client("sqs", region_name="eu-west-1")
    dlq_url = sqs.create_queue(QueueName="payments-dlq")["QueueUrl"]
    dlq_arn = sqs.get_queue_attributes(
        QueueUrl=dlq_url, AttributeNames=["QueueArn"]
    )["Attributes"]["QueueArn"]

    queue_url = sqs.create_queue(
        QueueName="payments-q",
        Attributes={
            "RedrivePolicy": json.dumps(
                {"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "3"}
            )
        },
    )["QueueUrl"]

    sqs.send_message(QueueUrl=queue_url, MessageBody='{"poison": true}')

    for attempt in range(1, 6):
        messages = sqs.receive_message(
            QueueUrl=queue_url, MaxNumberOfMessages=1, VisibilityTimeout=0
        ).get("Messages", [])
        print(f"attempt {attempt}: received {len(messages)}")   # never deleted — simulating failure

    for name, url in [("main", queue_url), ("dlq", dlq_url)]:
        depth = sqs.get_queue_attributes(
            QueueUrl=url, AttributeNames=["ApproximateNumberOfMessages"]
        )["Attributes"]["ApproximateNumberOfMessages"]
        print(f"{name}: {depth}")

main()