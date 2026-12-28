---
name: qa-security
description: >
  This skill should be used when the user wants basic security testing of their
  own app - "security check on staging", "check OWASP Top 10", "check the
  security headers", "can a user see another user's data", "is this input safe".
  Runs safe, non-destructive checks on an application
  the user owns or may test, and reports weaknesses with evidence. For a
  role-by-role permission matrix use qa-perms; for a review of source code
  changes use the security-review skill.
metadata:
  version: "0.1.0"
---

# Security check (QA level)

This finds common weaknesses. It is not a penetration test, and the report must
say so.

## Limits: agree on them first

Ask, and write down the answers:

1. Do you own this app, or have written permission to test it? **If not, stop.**
2. Which hosts are in scope? Third-party services never are.
3. Which test accounts may be used? Two of the same role, plus one of another.

Always:

- Test environments only. Production only for the header check, and only if asked.
- Use your own test accounts and records. Never open, change or copy real
  people's data. If some appears, stop, note that it happened, and do not save it.
- No password guessing, no flooding, no scanning of other hosts, no payloads
  that delete, change or extract data, no attempt to hide the testing.
- One harmless request that shows the weakness is enough. Do not go further.

## Checks

**Headers and cookies** (three ordinary GET requests):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_security.py" headers https://staging.example.com/ --authorized
```

The sign-in page usually has different cookies, so check a signed-in page in
the browser too (`cookie-list`).

| OWASP Top 10:2025 | Safe check |
| --- | --- |
| A01 Broken access control | As user A, open user B's test record by URL and by API. Call admin endpoints as a normal user. Expect 403 or 404 with no data. Use **qa-perms** for the full matrix |
| A02 Security misconfiguration | The header check, detailed error pages, default pages, directory listings |
| A03 Supply chain | With the source: `npm audit` or `pip-audit`. Report only what is reachable |
| A04 Cryptographic failures | HTTPS everywhere, no secrets or tokens in URLs or browser storage |
| A05 Injection | Enter `<b>qa</b>` and `'` in text fields. Is HTML shown as text everywhere it appears, including emails and exports? Does a quote cause a 500? |
| A06 Insecure design | Skip a step, change a price or quantity in the request, reuse a one-time code |
| A07 Authentication failures | Sign-out ends the session on the server, a password change ends other sessions, the error is the same for unknown users, a new session after sign-in |
| A08 Integrity failures | Do changed cookies, tokens or hidden fields get rejected? |
| A09 Logging and alerting | Ask the team whether failed sign-ins and refused access are logged |
| A10 Exceptional conditions | Missing, very long and wrong-type values give a clear 4xx, no stack trace, and access is not granted |

Upload fields: a renamed file, a wrong type and a too-large file
(`qa_data.py file`). Do not upload working malware.

A missing header on its own is usually low severity. A user reading another
user's data is S1.

## Report

For each weakness: what an attacker gains, exact steps with **test** data, the
request and response with tokens removed, severity with the reason, and the fix.

- Tell the user about an S1 at once, before finishing the rest.
- Security bugs go in a **restricted** Jira issue. Ask who may see them; do not
  post details in an ordinary ticket or channel.
- List what was not tested.
