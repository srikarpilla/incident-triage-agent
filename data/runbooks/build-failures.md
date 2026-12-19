# Build and pipeline failures

## When to use
A CI build, pipeline or workflow run fails. Compile errors, missing dependencies, failing unit tests after a merge.

## Steps
1. Open the failed run and find the first error in the log, not the last one.
2. Check whether the same commit built before. If the base branch is red too, revert the last merge.
3. For dependency errors, clear the build cache and pin the package version in the lockfile.
4. Re-run the job once. If it passes without changes, tag the test as flaky.

## Escalation
Ping the owning team if main stays red for more than 30 minutes.
