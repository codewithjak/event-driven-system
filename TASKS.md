# OrderFlow — Event-Driven Architecture Exercise

A learning project. The goal is **not** a feature-rich app — it is to build the smallest
domain that legitimately requires every core EDA mechanism, then exercise each one
deliberately on real AWS with a Docker-based local loop.

Claude issues one task at a time and reviews the result. This file is orientation only.

---

## The domain (deliberately tiny)

A customer places an order. Four things must then happen, independently:

| Consumer | Responsibility | Why it earns its place |
|---|---|---|
| `payments` | Authorize the card | Can fail → drives **saga / compensation** |
| `inventory` | Reserve stock | Can fail *after* payment succeeds → drives **compensating actions** |
| `notifications` | Email the customer | Wants only *some* events → drives **filtering** |
| `analytics` | Build a read model | Rebuilt from history → drives **replay** and **CQRS** |

Three entities, one workflow. Resist growing it.

## Target architecture

```
                    ┌─────────────────────────────────────────┐
   POST /orders ──> │  producer  (FastAPI → Lambda)           │
                    └────────────────┬────────────────────────┘
                                     │ transactional outbox
                                     ▼
                          SNS topic  orderflow-events
                     (fan-out + attribute filter policies)
             ┌───────────────┬───────┴───────┬───────────────┐
             ▼               ▼               ▼               ▼
        payments-q      inventory-q      notify-q       analytics-q
          + DLQ           + DLQ            + DLQ           + DLQ
             │               │               │               │
         hand-written     hand-written    Lambda          Lambda
         poll loop        poll loop     (event source   (event source
        (local process)  (local process)   mapping)        mapping)
             └──────── compare these two models ────────┘
```

**No containers.** Local emulation is `moto` (pip-installable, no daemon); deployed
compute is Lambda packaged as zips.

Two compute models on purpose, and losing containers doesn't cost us this: `payments`
and `inventory` are long-running processes where **you own the poll loop** — you see
long polling, visibility timeouts, batching, and heartbeats directly. `notifications`
and `analytics` are Lambdas where **the platform owns the loop** — you see event source
mapping, partial batch failure, and concurrency limits instead. The hand-written workers
run as local processes against real AWS queues; only the Lambdas get deployed. A
parallel EventBridge path arrives in Phase 5 for the same comparative reason.

## Stack

Python 3.12 · FastAPI · boto3 · Pydantic v2 · `moto` for the local loop · Terraform ·
Lambda (zip) · DynamoDB (idempotency, read model) · Postgres or SQLite (outbox, local
only) · GitHub Actions.

The backbone, compute, and IaC choices each get an ADR you write yourself — my defaults
above are a starting position to argue with, not a settled answer.

## Roadmap

| Phase | Covers |
|---|---|
| 0 | AWS account, cost guardrails, repo scaffold |
| 1 | Event catalog, envelope schema, the three ADRs |
| 2 | End-to-end slice against `moto` |
| 3 | Fan-out, filtering, DLQs, visibility timeouts, idempotency, retries, FIFO |
| 4 | Dual-write problem, outbox, saga, orchestration, CQRS, replay |
| 5 | EventBridge in parallel; Kinesis for contrast |
| 6 | Correlation IDs, tracing, CloudWatch alarms |
| 7 | Deploy to real AWS — Terraform, Lambda packaging, IAM, KMS |
| 8 | CI/CD and contract tests |
| 9 | Chaos testing: duplicates, delays, drops, load |
| 10 | Written deliverables: EDA pros/cons, AWS service comparison, cost analysis, runbooks |

Phase 3 is the densest and where most of the learning actually happens.

## Cost discipline

Dropping containers helpfully removed most of the cost risk: no Fargate tasks and no NAT
Gateway, which were the two big hourly charges. SNS, SQS, EventBridge, Lambda, and
on-demand DynamoDB are all effectively free at exercise volume — they bill per request,
so an idle stack costs nothing.

**The one remaining trap is Kinesis in Phase 5** — shards bill per hour whether or not
data flows. Delete the stream the moment that task is done. MSK is worse; that task is
deliberately read-and-write-up rather than provision-a-cluster.

Budget alarm before the first `terraform apply`; teardown runbook regardless. Both are
tasks, neither is optional — the point is the habit, not this month's bill.

## Notes

Each task names the concepts it teaches. Write a short note in `docs/notes/<task-id>.md`
as you finish. In a learning project the notes are the deliverable and the code is the
side effect — if you can't explain the concept afterward, the task isn't done.
