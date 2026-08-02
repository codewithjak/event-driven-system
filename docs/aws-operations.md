# AWS operations runbook

How to see what exists, check that the flow is working, watch for problems, and tear it
all down. Written against the current state of the project.

- **Account:** `525125475269`
- **Region:** `us-east-1`
- **Identity:** root (see *Credentials* below — this should be replaced with an IAM user)

All commands assume the AWS CLI is authenticated. Verify before anything else:

```bash
aws sts get-caller-identity
```

---

## 1. Resource inventory

Everything this project creates. All of it is made by `python -m scripts.setup_aws`.

| Resource | Name | Purpose | Hourly charge |
|---|---|---|---|
| SNS topic | `orderflow-events` | Fan-out backbone; every event is published here | none |
| SQS queue | `payments-q` | Filtered to `order.placed` | none |
| SQS queue | `inventory-q` | Filtered to `payment.authorized` — *not yet created* | none |
| SQS queue | `orders-q` | Filtered to `payment.failed` — *not yet created* | none |
| DynamoDB table | `processed-events` | Idempotency keys, on-demand billing | none |

Nothing in this project bills by the hour. Everything is per-request. An idle stack costs
nothing.

> `mapdoc-connect-LockTable-*` also exists in this account and belongs to a different
> project. Do not delete it.

### List what actually exists

```bash
aws sns list-topics --query 'Topics[].TopicArn' --output text
aws sqs list-queues --query 'QueueUrls' --output text
aws dynamodb list-tables --query 'TableNames' --output text
```

### Check subscriptions and filter policies

The filter policy is the most common thing to get wrong — a typo means a queue silently
receives nothing.

```bash
TOPIC=arn:aws:sns:us-east-1:525125475269:orderflow-events

# which queues are subscribed
aws sns list-subscriptions-by-topic --topic-arn $TOPIC \
  --query 'Subscriptions[].[Endpoint,SubscriptionArn]' --output table

# the filter policy and raw-delivery setting for one subscription
aws sns get-subscription-attributes --subscription-arn <SUBSCRIPTION_ARN> \
  --query 'Attributes.{Filter:FilterPolicy,Raw:RawMessageDelivery}'
```

`RawMessageDelivery` must be `"true"`. If it is not, consumers receive an SNS wrapper
around the message and `envelope_adapter.validate_json` will fail.

### Check the queue access policy

Real SQS rejects messages from SNS unless the queue policy allows it. If a publish
succeeds but nothing arrives, check this first — the failure is silent.

```bash
aws sqs get-queue-attributes \
  --queue-url https://sqs.us-east-1.amazonaws.com/525125475269/payments-q \
  --attribute-names Policy RedrivePolicy VisibilityTimeout
```

---

## 2. Is the flow working?

### Queue depth

```bash
aws sqs get-queue-attributes \
  --queue-url https://sqs.us-east-1.amazonaws.com/525125475269/payments-q \
  --attribute-names ApproximateNumberOfMessages \
                    ApproximateNumberOfMessagesNotVisible \
                    ApproximateNumberOfMessagesDelayed
```

| Attribute | Meaning |
|---|---|
| `ApproximateNumberOfMessages` | Waiting to be picked up |
| `ApproximateNumberOfMessagesNotVisible` | Picked up, being processed, not yet deleted |
| `ApproximateNumberOfMessagesDelayed` | Not yet available |

**Reading it:**

- Visible climbing, NotVisible zero → no consumer is running
- NotVisible stuck above zero → a consumer received messages and never deleted them
  (crashed, or the handler throws before `delete_message`)
- Both zero after a publish → the message never arrived; check the filter policy and
  queue access policy

### Peek at a message without consuming it

```bash
aws sqs receive-message \
  --queue-url https://sqs.us-east-1.amazonaws.com/525125475269/payments-q \
  --max-number-of-messages 1 \
  --visibility-timeout 0
```

`--visibility-timeout 0` returns it to the queue immediately, so a running worker still
gets it. Without that flag you hide the message from your own worker for 30 seconds.

Note this still increments the receive count, which counts toward `maxReceiveCount` and
can push a message to the DLQ.

### Empty a queue during testing

```bash
aws sqs purge-queue --queue-url https://sqs.us-east-1.amazonaws.com/525125475269/payments-q
```

Deletes everything, cannot be undone, and can only be run once every 60 seconds.

### Check what idempotency has recorded

```bash
aws dynamodb scan --table-name processed-events --max-items 10
```

If a message is being skipped as a duplicate when it should not be, its `event_id` is in
here. `scan` reads the whole table — fine at this size, never do it on a real one.

---

## 3. Monitoring

Everything above is manual. These are the metrics to watch, and the alarms worth having.

### The metrics that matter

**SQS** — namespace `AWS/SQS`, dimension `QueueName`:

| Metric | Why it matters |
|---|---|
| `ApproximateAgeOfOldestMessage` | **The single most useful metric.** Rising = consumers can't keep up or are down |
| `ApproximateNumberOfMessagesVisible` | Backlog depth |
| `NumberOfMessagesSent` / `Deleted` | Sent minus deleted diverging = messages failing |
| `NumberOfEmptyReceives` | How much you are paying to poll nothing |

**SNS** — namespace `AWS/SNS`:

| Metric | Why it matters |
|---|---|
| `NumberOfMessagesPublished` | Producer activity |
| `NumberOfNotificationsFailed` | Delivery to a queue failed — usually a policy problem |
| `NumberOfNotificationsFilteredOut` | Confirms filter policies are doing something |

**DynamoDB** — namespace `AWS/DynamoDB`:

| Metric | Why it matters |
|---|---|
| `ConsumedWriteCapacityUnits` | Idempotency write volume, and the cost driver |
| `UserErrors` | Includes conditional-check failures, i.e. duplicates caught |
| `ThrottledRequests` | Should be zero on on-demand |

### Read a metric from the CLI

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/SQS \
  --metric-name ApproximateAgeOfOldestMessage \
  --dimensions Name=QueueName,Value=payments-q \
  --start-time "$(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%SZ)" \
  --end-time "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --period 300 --statistics Maximum
```

SQS metrics arrive every 5 minutes and are free. Custom metrics and high-resolution
alarms are not.

### Alarms worth creating

**1. Consumer stalled** — the one alarm to have if you only have one. Fires when a message
has been sitting unprocessed for over 5 minutes:

```bash
aws cloudwatch put-metric-alarm \
  --alarm-name payments-q-backlog-age \
  --namespace AWS/SQS \
  --metric-name ApproximateAgeOfOldestMessage \
  --dimensions Name=QueueName,Value=payments-q \
  --statistic Maximum --period 300 --evaluation-periods 1 \
  --threshold 300 --comparison-operator GreaterThanThreshold
```

**2. Anything in a DLQ** — a DLQ should always be empty. One message in it is an
incident, so the threshold is zero:

```bash
aws cloudwatch put-metric-alarm \
  --alarm-name payments-dlq-not-empty \
  --namespace AWS/SQS \
  --metric-name ApproximateNumberOfMessagesVisible \
  --dimensions Name=QueueName,Value=payments-dlq \
  --statistic Maximum --period 300 --evaluation-periods 1 \
  --threshold 0 --comparison-operator GreaterThanThreshold
```

**3. SNS delivery failures** — `NumberOfNotificationsFailed > 0` means published messages
are not reaching queues. Almost always a queue policy problem.

To be notified, create an SNS topic for alerts, subscribe your email to it, and add
`--alarm-actions <that topic ARN>` to each alarm. Without an action an alarm changes
state in the console and tells nobody.

### Logs

Workers currently `print` to the terminal. Nothing is in CloudWatch Logs because nothing
runs on AWS yet — the API and workers are local processes. Once anything is deployed to
Lambda, its logs land in `/aws/lambda/<function-name>` automatically.

The thing to preserve when that happens: every log line should include `correlation_id`,
so one customer request can be traced across all consumers with a single query.

---

## 4. Cost

### Current pricing shape

| Service | Free allowance per month | Then |
|---|---|---|
| SQS | 1,000,000 requests | ~$0.40 per million |
| SNS | 1,000,000 publishes | ~$0.50 per million; SQS deliveries free |
| DynamoDB | 25 GB storage | on-demand, roughly $0.60–1.25 per million writes |

Confirm against the current AWS pricing pages before relying on these numbers.

**The thing that accumulates while you are not looking** is a poll loop. Each
`receive_message` is a billable request even when it returns nothing. At
`WaitTimeSeconds=20` that is 3 requests/minute, about 130,000/month per worker — inside
the free tier. At `WaitTimeSeconds=0` the same idle worker makes millions per day.

Always long-poll.

### Check actual usage

```bash
aws ce get-cost-and-usage \
  --time-period Start=$(date -u +%Y-%m-01),End=$(date -u +%Y-%m-%d) \
  --granularity MONTHLY --metrics UnblendedCost \
  --group-by Type=DIMENSION,Key=SERVICE
```

Cost Explorer charges a small fee per API request. The console equivalents are free:
**Billing → Free tier** for usage against allowances, **Billing → Bills** for the current
month.

### Budget alarm

```bash
aws budgets create-budget --account-id 525125475269 --budget '{
  "BudgetName": "monthly-total",
  "BudgetLimit": {"Amount": "5", "Unit": "USD"},
  "TimeUnit": "MONTHLY",
  "BudgetType": "COST"
}'
```

Add an email notification in the Billing console afterwards, or pass
`--notifications-with-subscribers`. This covers the whole account, not just this project.

---

## 5. Credentials

Currently authenticating as **root** (`arn:aws:iam::525125475269:root`) via `aws login`,
which is why `botocore[crt]`/`awscrt` is required — the login credential provider needs it.

This should be replaced. Root cannot be scoped, cannot be restricted, and can close the
account. Create an IAM user with `AmazonSNSFullAccess`, `AmazonSQSFullAccess`, and
`AmazonDynamoDBFullAccess`, generate an access key, and run `aws configure`. That also
removes the `awscrt` dependency.

Credentials live in `~/.aws/`, never in `.env` or anywhere inside this repository.

---

## 6. Teardown

Deletes everything this project created. Leaves the unrelated `mapdoc-connect-*` table
alone.

```bash
TOPIC=arn:aws:sns:us-east-1:525125475269:orderflow-events

# subscriptions first
for arn in $(aws sns list-subscriptions-by-topic --topic-arn $TOPIC \
             --query 'Subscriptions[].SubscriptionArn' --output text); do
  aws sns unsubscribe --subscription-arn "$arn"
done

aws sns delete-topic --topic-arn $TOPIC

for q in payments-q inventory-q orders-q; do
  url=$(aws sqs get-queue-url --queue-name $q --query QueueUrl --output text 2>/dev/null) \
    && aws sqs delete-queue --queue-url "$url"
done

aws dynamodb delete-table --table-name processed-events
```

Then confirm nothing is left:

```bash
aws sns list-topics --query 'Topics[].TopicArn' --output text
aws sqs list-queues --query 'QueueUrls' --output text
aws dynamodb list-tables --query 'TableNames' --output text
```

Queue deletion takes up to 60 seconds to propagate; a queue with the same name cannot be
recreated during that window.

Since nothing bills by the hour, teardown is about hygiene rather than cost — until
Phase 5, where Kinesis shards bill hourly and teardown becomes mandatory.
