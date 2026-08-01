import boto3
from botocore.exceptions import ClientError
from moto import mock_aws

from orderflow.envelope import OrderPlacedEnvelope
from orderflow.events import OrderPlaced

TABLE = "processed-events"


def already_processed(dynamodb, event_id) -> bool:
    try:
        dynamodb.put_item(
            TableName=TABLE,                        
            Item={"event_id": {"S": str(event_id)}},
            ConditionExpression="attribute_not_exists(event_id)",
        )
        return False
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return True
        raise


@mock_aws
def main():
    dynamodb = boto3.client("dynamodb", region_name="eu-west-1")
    dynamodb.create_table(
        TableName=TABLE,
        KeySchema=[{"AttributeName": "event_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "event_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    envelope = OrderPlacedEnvelope(
        correlation_id="req-1",
        payload=OrderPlaced(order_id="o1", customer_id="c1", amount_cents=2500),
    )

    for attempt in range(1, 4):
        if already_processed(dynamodb, envelope.event_id):
            print(f"delivery {attempt}: skipped (duplicate)")
        else:
            print(f"delivery {attempt}: CHARGING {envelope.payload.amount_cents} cents")


   dynamodb = boto3.client("dynamodb", region_name="eu-west-1")
   dynamodb.create_table(
       TableName="processed-events",
       KeySchema=[{"AttributeName": "event_id", "KeyType": "HASH"}],
       AttributeDefinitions=[{"AttributeName": "event_id", "AttributeType": "S"}],
       BillingMode="PAY_PER_REQUEST",
   )


main()
