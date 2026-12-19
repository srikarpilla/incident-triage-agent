# Bad configuration or feature flag change

## When to use
A config change, environment variable, feature flag or yaml file was edited and behaviour changed. Wrong setting values, missing secret, misconfigured endpoint.

## Steps
1. Find the most recent config change in the config repository.
2. Diff it against the previous version and look for typos, wrong environment names or missing keys.
3. Revert the change or turn the feature flag off.
4. Restart the service only if it does not reload config on its own.
5. Add a validation check for that key in CI.

## Escalation
Tell the team that owns the config repository.
