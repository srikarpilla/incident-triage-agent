# Flaky and intermittent test failures

## When to use
A test passes on retry, fails only on some runners, or fails only when run together with other tests.

## Steps
1. Re-run the failing test alone ten times to confirm it is intermittent.
2. Look for shared state: temp files, ports, database rows, test ordering, wall-clock time.
3. Quarantine the test with a skip marker and open a ticket for the owner.
4. Fix the root cause before removing the marker.

## Escalation
None needed unless the flaky test blocks release branches.
