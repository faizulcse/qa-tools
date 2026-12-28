---
name: qa-perf
description: >
  This skill should be used when the user wants speed or load tested - "is the
  dashboard slow", "measure page load", "check Core Web Vitals", "load test the
  API", "how many users can it handle", "stress test staging", "write a k6
  script", "is it slower than the last release". Measures one page in the
  browser, or runs k6 load tests with limits and compares runs. For checking
  that an endpoint is correct use qa-test-api.
metadata:
  version: "0.1.0"
---

# Performance test

Script: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_perf.py"` (`$F`). Load tests
need [k6](https://grafana.com/docs/k6/latest/set-up/install-k6/); page speed
needs only playwright-cli.

## Which one

| Question | Use |
| --- | --- |
| Is this page slow for one person? | `page` |
| Does it hold up with N users? | `load` |
| Where does it break? | `stress` |
| Does it survive a sudden rush? | `spike` |
| Does it get worse over hours? | `soak` |

## Page speed

Open the page with qa-test-ui's commands, signed in if needed, then:

```bash
$F page -s qa --runs 5 --out qa-results/perf/dashboard.json
```

Report the median and the range. If the range is wide, run more. Explain the
cause using the slowest requests, page weight and blocked time, not only the
score.

## Load test

**A load test can take a shared system down.** Before any run, agree with the
user on:

1. The target. Never production, unless its owner has planned it. Never a third
   party, such as a payment provider, that the app calls: mock or avoid it.
2. Users, duration and time of day, and who else uses the environment.
3. **The limits, before seeing results**: p95 response time and error rate, from
   the requirement or the current numbers. Do not invent them silently.

```bash
$F new perf/checkout.js --url https://staging.example.com --path cart --path checkout --profile smoke
$F plan perf/checkout.js        # sends nothing
$F run perf/checkout.js --yes   # only after the user approves this plan
```

Write `--path` without a leading slash: Git Bash on Windows rewrites it.

- **Show the `plan` output and ask before every run.** `--yes` records the
  user's agreement to that target, load and duration. A bigger run needs a new OK.
- Always start with `smoke` (1 user). Fix the script until its checks pass, then
  raise the load in steps.
- Edit the marked part of the script to follow what a real user does, with
  pauses. Use different accounts and records for each virtual user, or caching
  will make the result look better than it is. For a target rate instead of a
  number of users, use k6's `constant-arrival-rate` executor.
- Secrets go in the environment: `--env TOKEN` checks that it is set.
- Run long tests in the background. Stop if errors climb or anyone complains.
- Generated data stays in the environment. Plan the clean-up.

An existing JMeter plan can be kept: `jmeter -n -t plan.jmx -l out.jtl -e -o report`.
The same rules about permission apply.

## Read the result

`run` prints the verdict; `report FILE` prints it again.
`compare OLD NEW` needs the same script, load and environment.

| What you see | Likely place to look |
| --- | --- |
| Waiting time grows with users | Server, database, locks |
| Getting a connection is slow | Connection pool, proxy, or the computer running k6 |
| Median fine, p99 very high | A few slow queries, garbage collection, cold caches |
| Errors start at a fixed load | A limit: rate limiter, pool size, memory |
| Fast responses with failed checks | An error page returned quickly: not a good result |
| k6 dropped iterations | The computer running k6 was the limit: do not trust the run |

These are starting points. Confirm with server metrics before naming a cause.

## Report

Lead with the answer: "Checkout holds 50 users: p95 is 410 ms, limit 500 ms."
Then the limits, the load, the environment and how it differs from production,
the results, the likely cause with evidence, and what was not tested.
