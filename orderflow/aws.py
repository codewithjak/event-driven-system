
import os
from dotenv import load_dotenv
import boto3


load_dotenv()
REGION = os.environ.get("AWS_REGION") or None
ENDPOINT_URL = os.environ.get("AWS_ENDPOINT_URL") or None


def client(service: str):
    return boto3.client(service, region_name=REGION, endpoint_url=ENDPOINT_URL)
