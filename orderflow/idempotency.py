import boto3
from botocore.exceptions import ClientError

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
