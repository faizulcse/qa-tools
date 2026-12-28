# qa-checks

Specialist checks that go beyond the test plan.

## Install

```
/plugin install qa-checks@qa-tools
```

Restart Claude Code so the skills load.

## Skills

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-a11y` | "check accessibility on checkout", "can this be used with a keyboard?" | Confirmed WCAG findings and what still needs a person |
| `qa-explore` | "explore this feature", "try to break the checkout" | A charter, session notes, confirmed bugs, coverage |
| `qa-visual` | "did the UI change?", "compare staging and production", "does this match Figma?" | A picture of the differences, layouts at four widths |
| `qa-security` | "security check on staging", "check the security headers" | Weaknesses with evidence and fixes |
| `qa-data` | "generate 50 users", "make a 5 MB PDF", "mask this export" | Records, edge values, upload files, masked copies |

## Requirements

- **qa-agent** with playwright-cli set up. Python 3.8+.
- Figma comparison needs the Figma connector, or an exported PNG.

## Files

| File | Purpose |
| --- | --- |
| `scripts/qa_a11y.py` | `scan`, `keyboard` and `reflow` on the open page |
| `scripts/qa_visual.py` | Baselines, image comparison and responsive widths |
| `scripts/qa_security.py` | Passive check of headers, cookies and cross-origin access |
| `scripts/qa_data.py` | `gen`, `edges`, `file` and `mask` |
| `templates/session-notes.md` | Notes for an exploratory session |
| `agents/` | `exploratory-tester` and `accessibility-tester` |

Baselines are kept in `qa-baselines/`; commit them to share them.

## Safety

- Security checks are only for apps you own or may test. They send no attack
  payloads and are not a penetration test.
- Automatic accessibility checks find part of the problems. No findings does not
  mean the page is accessible.
- A baseline is saved only after a person has looked at it.
- Generated people are invented. Masking finds patterns; read the result before
  sharing it.
