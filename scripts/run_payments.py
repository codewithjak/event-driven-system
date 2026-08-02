import os

from orderflow.aws import client
from orderflow.consumers.payments import run

TOPIC_NAME = os.environ.get("ORDERFLOW_TOPIC_NAME", "orderflow-events")
QUEUE_NAME = os.environ.get("ORDERFLOW_QUEUE_NAME", "payments-q")


def main():
    sns = client("sns")
    sqs = client("sqs")
    dynamodb = client("dynamodb")

    topic_arn = sns.create_topic(Name=TOPIC_NAME)["TopicArn"]
    queue_url = sqs.get_queue_url(QueueName=QUEUE_NAME)["QueueUrl"]

    print(f"polling {queue_url}")
    run(sqs, queue_url, dynamodb, sns, topic_arn)


main()
