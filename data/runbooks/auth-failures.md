# Authentication and token failures

## When to use
Users get 401 or 403 errors, API tokens are rejected, service accounts are unauthorized, or tokens expire earlier than expected.

## Steps
1. Decode the failing token and check its expiry time and audience.
2. Check whether the signing key or secret was rotated recently.
3. Verify the clock on the failing host. Clock drift breaks token validation.
4. Issue a fresh token for the affected service account and retry.

## Escalation
Contact the identity team if more than one service is rejecting tokens.
