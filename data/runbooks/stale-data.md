# Stale or missing data

## When to use
Dashboards show yesterday's numbers, a nightly job did not finish, search results are outdated, or a table has no new rows.

## Steps
1. Check when the last successful run of the ingestion job happened.
2. Read the job log for the first failure and any upstream schema change.
3. Re-run the job for the missing time window.
4. Rebuild the search index or cache that depends on the table.

## Escalation
Notify the data team if the backfill takes more than two hours.
