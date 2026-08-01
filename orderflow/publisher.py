import boto3

def publish(envelope, topic_arn:str, client=None) -> str:
    client = client or boto3.client("sns")
    response = client.publish(
        TopicArn = topic_arn,
        Message = envelope.model_dump_json(),
        MessageAttributes = {
            "event_type": {"DataType": "String", "StringValue": envelope.event_type},
        }
    )

    return response['MessageId']
