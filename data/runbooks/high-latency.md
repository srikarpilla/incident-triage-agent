# High latency and slow responses

## When to use
Requests are slow, p99 latency is up, users report pages taking many seconds to load, or clients see timeouts.

## Steps
1. Check the latency graphs to see which endpoint got slower and when.
2. Look at CPU and memory on the service. High CPU usually means a hot code path or a traffic spike.
3. Check slow query logs on the database the service uses.
4. Scale out the service by two instances if traffic is the cause.
5. Add a ticket to profile the slow endpoint.

## Escalation
Escalate to the service owner if p99 stays above the SLO for 20 minutes.
