# Rolling back a bad deploy

## When to use
Errors, 502 or 503 responses or restarting pods started right after a release, a deploy or a rollout. A new version is throwing exceptions, or the error rate is higher than with the old version.

## Steps
1. Compare the error rate before and after the release time on the dashboard.
2. Roll back to the previous release tag using the deploy tool.
3. Confirm the error rate drops back to normal.
4. Freeze further deploys to the service until the cause is understood.

## Escalation
Tell the release manager when a rollback happens.
