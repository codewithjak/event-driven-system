import boto3
from moto import mock_aws

from orderflow.envelope import OrderPlacedEnvelope
from orderflow.events import OrderPlaced
from orderflow.publisher import publish
from orderflow.envelope import envelope_adapter



@mock_aws
def main():
    sns = boto3.client("sns", region_name="eu-west-1")
    sqs = boto3.client("sqs", region_name="eu-west-1")

    topic_arn = sns.create_topic(Name="orderflow-events")["TopicArn"]
    queue_url = sqs.create_queue(QueueName="payments-q")["QueueUrl"]
    queue_arn = sqs.get_queue_attributes(
        QueueUrl=queue_url, AttributeNames=["QueueArn"]
    )["Attributes"]["QueueArn"]

    sns.subscribe(TopicArn=topic_arn, Protocol="sqs", Endpoint=queue_arn,  
    Attributes={"RawMessageDelivery": "true"},
    )

    envelope = OrderPlacedEnvelope(
        correlation_id="req-1",
        payload=OrderPlaced(order_id="o1", customer_id="c1", amount_cents=2500),
    )
    publish(envelope, topic_arn, client=sns)

    messages = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=1,  
    MessageAttributeNames=["All"])["Messages"]

    env = envelope_adapter.validate_json(messages[0]["Body"])
    print("parsed: ", type(env).__name__)
    print("amount: ", env.payload.amount_cents)

    sqs.delete_message(
    QueueUrl=queue_url,
    ReceiptHandle=messages[0]["ReceiptHandle"],
    )
    print("deleted")



main()



