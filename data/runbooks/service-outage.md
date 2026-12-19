# Service outage

## When to use
A service is down, returns 502 or 503, is not responding to health checks, or pods are crash looping.

## Steps
1. Confirm the outage from the monitoring dashboard and the load balancer health checks.
2. Check the pods or instances: restarts, out of memory kills, failing readiness probes.
3. Look at the last deploy. If it went out in the last hour, roll it back.
4. If the service depends on other services, check their health before restarting anything.
5. Post an update in the incident channel every 15 minutes.

## Escalation
Sev1 outages page the on-call engineer immediately.
