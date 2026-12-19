# Duplicate or incorrect records

## When to use
The same row shows up twice, totals do not match, wrong values appear in reports, or records were written with the wrong customer.

## Steps
1. Find the first bad record and note when it was written.
2. Check whether a job ran twice or a retry replayed a message.
3. Compare against the source system to see which side is correct.
4. Write a one-off script to remove the duplicates and keep a backup of the removed rows.
5. Add a unique constraint or idempotency key to stop it happening again.

## Escalation
Tell the data team before changing production tables.
