# SSO and user login failures

## When to use
Users cannot log in, the login page loops back to itself, the identity provider returns an error, or password resets do not arrive.

## Steps
1. Check the identity provider status page.
2. Test login with a fresh account in a private browser window to rule out cookies.
3. Check the redirect URI and callback URL settings for the application.
4. Look at the session store for errors or full memory.

## Escalation
Page the identity team if login fails for all users.
