from orderflow.envelope import OrderPlacedEnvelope
from orderflow.events import OrderPlaced
from orderflow.publisher import publish
from moto import mock_aws
import boto3


@mock_aws
def main():
    sns = boto3.client("sns", region_name="eu-west-1")
    topic_arn = sns.create_topic(Name="orderflow-events")["TopicArn"]
    print("topic:", topic_arn)

    envelope = OrderPlacedEnvelope(
        correlation_id="req-1",
        payload=OrderPlaced(order_id="o1", customer_id="c1", amount_cents=2500),
    )
    print("published:", publish(envelope, topic_arn, client=sns))


main()
