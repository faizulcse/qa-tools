# qa-suite

Answers three questions around a build: does it basically work, what could this
change have broken, and are we ready to release?

## Install

```
/plugin install qa-suite@qa-tools
```

Restart Claude Code so the skills load.

## Skills

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-smoke` | "smoke test staging", "is the new build OK?" | One PASS or FAIL line and a table of the critical paths |
| `qa-regress` | "what should I retest for this PR?", "did anything break since the last run?" | An ordered list of cases with reasons, changed areas with no case, and a comparison with the previous run |
| `qa-release` | "are we ready to release?", "go or no-go?" | GO, GO WITH CONDITIONS or NO-GO with blockers, risks and gaps |

## Requirements

- **qa-agent**, which runs and records the cases. Python 3.8+ and git.
- **qa-loop** results files are used by `qa-release` when they exist.
- `qa-regress` works best with the app's source code.

## Files

| File | Purpose |
| --- | --- |
| `scripts/qa_impact.py` | Changed files and commits on a branch, and recorded cases that may match |
| `scripts/qa_compare.py` | Saves a run (`.qa-suite/runs/`) and compares two runs or Playwright reports |
| `scripts/qa_release.py` | Collects results into a release suggestion by fixed rules |
| `templates/smoke.md` | The list of critical paths, saved as `docs/smoke.md` |
| `agents/` | `smoke-tester` and `regression-tester`, for long runs in their own context |

Add `.qa-suite/` to `.gitignore` unless you want to share saved runs.

## Safety

- Lists are shown for your OK before anything runs.
- Cases that did not run are never counted as passed.
- The release suggestion can be made stricter, not softer. People decide.
