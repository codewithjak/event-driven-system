# event-driven-system

OrderFlow — a learning project exercising event-driven architecture on AWS (SNS, SQS,
DynamoDB). See `TASKS.md` for the domain and roadmap.

## Setup

Requires Python 3.12.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### Configuration

Create a `.env` file in the project root:

```
AWS_REGION=us-east-1
ORDERFLOW_TOPIC_NAME=orderflow-events
ORDERFLOW_QUEUE_NAME=payments-q
```

`.env` is gitignored and never committed.

**AWS credentials do not go in `.env`.** Configure them with the AWS CLI so they live in
`~/.aws/`, outside this repository:

```bash
aws configure
```

Verify with `aws sts get-caller-identity`.

To run against a local fake AWS instead, add `AWS_ENDPOINT_URL=http://localhost:5000` and
fake credentials to `.env`, and start `moto_server -p 5000`.

## Running

Create the SNS topic, SQS queue, and subscription in your AWS account:

```bash
python -m scripts.setup_aws
```

Scripts are run as modules from the project root, so `orderflow` is importable:

| Script | What it demonstrates |
|---|---|
| `python -m scripts.setup_aws` | Creates topic, queue, queue policy, subscription |
| `python -m scripts.try_publish` | Publishes one envelope to SNS |
| `python -m scripts.try_fanout` | Full flow: publish, fan out, consume, chain |
| `python -m scripts.try_dlq` | Dead-letter queue after `maxReceiveCount` |
| `python -m scripts.try_idempotency` | Duplicate suppression via conditional write |

Only `setup_aws` talks to real AWS. The `try_*` scripts wrap themselves in `@mock_aws`
and run entirely in-process against a fake.

## Layout

```
orderflow/
├── events.py       payload models, one per event type
├── envelope.py     tagged-union envelope + envelope_adapter
├── publisher.py    publish an envelope to SNS
├── idempotency.py  duplicate suppression via DynamoDB conditional write
├── aws.py          boto3 client factory (reads AWS_REGION, AWS_ENDPOINT_URL)
└── consumers/      payments, inventory, orders
```
