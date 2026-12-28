# Smoke checks

Critical paths only: if one of these fails, the build is not worth testing.
Keep it to 5-10 checks that finish in about 10 minutes.

- Environment: <<https://staging.example.com>>
- Accounts: <<role, and which .env variables hold the credentials>>

| ID | Path | Type | Steps | Expected result | Needs |
| --- | --- | --- | --- | --- | --- |
| SMOKE-01 | App loads | ui | Open the home page | The sign-in form is shown, no console errors | - |
| SMOKE-02 | Sign in | ui | Sign in as <<role>> | <<Dashboard heading>> is shown | SMOKE-01 |
| SMOKE-03 | API is up | api | GET <</health>> | 200 | - |

`Needs` lists checks that must pass first. When one fails, everything that
needs it is recorded as Blocked, not run.
