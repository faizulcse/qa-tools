# qa-perf

Measures how fast a page is, and how much load an app can take.

## Install

```
/plugin install qa-perf@qa-tools
```

Restart Claude Code so the skills load.

## Skills

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-perf` | "is the dashboard slow?", "load test the API", "is it slower than last release?" | Core Web Vitals for a page, or a k6 run judged against agreed limits |

## Requirements

- Page speed: playwright-cli (set up by qa-agent).
- Load tests: [k6](https://grafana.com/docs/k6/latest/set-up/install-k6/). Python 3.8+.

## Files

| File | Purpose |
| --- | --- |
| `scripts/qa_perf.py` | `page`, `new`, `plan`, `run`, `report` and `compare` |
| `templates/load-test.js` | The k6 script that `new` fills in |

## Safety

- `plan` shows the target, users and duration and sends nothing. `run` refuses to
  start without `--yes`, which is added only after you approve that plan.
- Never aimed at production unless its owner planned it.
- Secrets come from the environment and are not printed.
