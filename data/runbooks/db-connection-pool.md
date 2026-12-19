# Database connection pool exhaustion

## When to use
Logs show "too many connections", "connection pool exhausted" or requests hang waiting for a database connection.

## Steps
1. Check the number of open connections on the database against the configured maximum.
2. Find long running transactions and idle in transaction sessions and terminate them.
3. Restart the service that leaks connections, one instance at a time.
4. Review the pool size setting and raise it only if the database has headroom.

## Escalation
Page the data team if the database itself is above 90 percent of its connection limit.
