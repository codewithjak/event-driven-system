import boto3
from moto import mock_aws
import json

from orderflow.envelope import OrderPlacedEnvelope, OrderCancelledEnvelope
from orderflow.events import OrderPlaced, OrderCancelled
from orderflow.publisher import publish
from orderflow.envelope import envelope_adapter
from orderflow.consumers.payments import poll_once
from orderflow.consumers import inventory
from orderflow.consumers import orders




@mock_aws
def main():
    sns = boto3.client("sns", region_name="eu-west-1")
    sqs = boto3.client("sqs", region_name="eu-west-1")

    dynamodb = boto3.client("dynamodb", region_name="eu-west-1")
    dynamodb.create_table(
        TableName="processed-events",
        KeySchema=[{"AttributeName": "event_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "event_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    topic_arn = sns.create_topic(Name="orderflow-events")["TopicArn"]
    queue_url = sqs.create_queue(QueueName="payments-q")["QueueUrl"]
    queue_arn = sqs.get_queue_attributes(
        QueueUrl=queue_url, AttributeNames=["QueueArn"]
    )["Attributes"]["QueueArn"]

    sns.subscribe(
        TopicArn=topic_arn,
        Protocol="sqs",
        Endpoint=queue_arn,
        Attributes={
            "RawMessageDelivery": "true",
            "FilterPolicy": json.dumps({"event_type": ["order.placed"]}),
        },
    )

    inventory_url = sqs.create_queue(QueueName="inventory-q")["QueueUrl"]
    inventory_arn = sqs.get_queue_attributes(
        QueueUrl=inventory_url, AttributeNames=["QueueArn"]
    )["Attributes"]["QueueArn"]

    orders_url = sqs.create_queue(QueueName="orders-q")["QueueUrl"]
    orders_arn = sqs.get_queue_attributes(
        QueueUrl=orders_url, AttributeNames=["QueueArn"]
    )["Attributes"]["QueueArn"]

    sns.subscribe(
        TopicArn=topic_arn,
        Protocol="sqs",
        Endpoint=orders_arn,
        Attributes={
            "RawMessageDelivery": "true",
            "FilterPolicy": json.dumps({"event_type": ["payment.failed"]}),
        },
    )

    sns.subscribe(
        TopicArn=topic_arn,
        Protocol="sqs",
        Endpoint=inventory_arn,
        Attributes={
            "RawMessageDelivery": "true",
            "FilterPolicy": json.dumps({"event_type": ["payment.authorized"]}),
        },
    )


    envelope = OrderPlacedEnvelope(
        correlation_id="req-1",
        payload=OrderPlaced(order_id="o1", customer_id="c1", amount_cents=50_000),
    )
    publish(envelope, topic_arn, client=sns)
    publish(envelope, topic_arn, client=sns)
    publish(
        OrderCancelledEnvelope(
            correlation_id="req-1",
            payload=OrderCancelled(
                order_id="o1", customer_id="c1", inventory_id="i1",
                payment_id="p1", reason="out of stock",
            ),
        ),
        topic_arn,
        client=sns,
    )

    depth = sqs.get_queue_attributes(
        QueueUrl=queue_url, AttributeNames=["ApproximateNumberOfMessages"]
    )["Attributes"]["ApproximateNumberOfMessages"]
    print("messages in queue:", depth)

    poll_once(sqs, queue_url, dynamodb, sns, topic_arn)
    inventory.poll_once(sqs, inventory_url)
    orders.poll_once(sqs, orders_url, sns, topic_arn)

main()



