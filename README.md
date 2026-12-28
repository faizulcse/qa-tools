# qa-tools

A Claude Code / Cowork plugin marketplace with nine plugins:

- **qa-agent**: an agentic QA assistant for manual testing. It turns tickets
  into test plans, runs them in a browser or against an API, files bugs, and
  writes reports.
- **qa-loop**: the retest loop on top of qa-agent. It shows what changed on a
  ticket since your last comment, keeps a ledger of test data you changed
  (and checks it's restored), adds safe browser helpers (tab guard, yopmail
  codes, toasts, waits), checks permissions, renders the report and the Jira
  draft from one results file with evidence guardrails, remembers decisions
  and posts lint-checked Jira comments.
- **qa-annotate**: marks failing screenshots with a box and the failing
  reason, an Expected / Actual banner from the test record, and blur over
  personal data, in a separate marked copy.
- **qa-suite**: smoke tests, regression selection from a code change, and a
  go / no-go release summary.
- **qa-checks**: accessibility, exploratory, visual and security checks, and
  test data.
- **qa-perf**: page speed and k6 load tests.
- **qa-mobile**: native Android and iOS apps through Appium.
- **git-agent**: drafts a commit message (title + description) from your
  current changes, in the repo's existing style.
- **pw-setup-agent**: sets up a Playwright + TypeScript test project at the
  repository root, adopting and amending what's already there, with page
  objects, fixtures and typed test data, and checks that it follows the
  conventions.

You don't need MCP servers or connectors (comparing a page with Figma is the one
exception). Everything runs on small bundled scripts.

## Quick start

### Step 1: Check the prerequisites

| You need | For | Check with |
| --- | --- | --- |
| [Claude Code](https://claude.com/claude-code) | everything | `claude --version` |
| Python 3.8+ | every plugin except pw-setup-agent (standard library only, no `pip install`) | `python3 --version` |
| git | git-agent, qa-suite | `git --version` |
| Node 20.12+ | pw-setup-agent | `node --version` |
| Node 18+ | browser testing only (optional) | `node --version` |
| k6 | qa-perf load tests only (optional) | `k6 version` |
| Appium 2+ | qa-mobile only (optional) | `appium --version` |

### Step 2: Install the plugins

Inside a Claude Code session:

```
/plugin marketplace add faizulcse/qa-tools
/plugin install qa-agent@qa-tools
/plugin install qa-loop@qa-tools
/plugin install qa-annotate@qa-tools
/plugin install qa-suite@qa-tools
/plugin install qa-checks@qa-tools
/plugin install qa-perf@qa-tools
/plugin install qa-mobile@qa-tools
/plugin install git-agent@qa-tools
/plugin install pw-setup-agent@qa-tools
```

Or from a terminal:

```bash
claude plugin marketplace add faizulcse/qa-tools
claude plugin install qa-agent@qa-tools
claude plugin install qa-loop@qa-tools
claude plugin install qa-annotate@qa-tools
claude plugin install qa-suite@qa-tools
claude plugin install qa-checks@qa-tools
claude plugin install qa-perf@qa-tools
claude plugin install qa-mobile@qa-tools
claude plugin install git-agent@qa-tools
claude plugin install pw-setup-agent@qa-tools
```

Install only the plugins you need. Restart Claude Code
after installing so the skills load.

**That's all you need for** requirements analysis, API testing, bug reports,
test reports, and commit drafting. Steps 3 and 4 are optional.

### Step 3 (optional): Set up browser testing

You need this only if you want qa-agent to click through a web app in a real
browser. Pick **one** of these options.

**A. Let Claude do it.** Open Claude Code in the folder where you want to
work and say:

> set up the qa-agent workspace for browser testing

Claude runs the plugin's setup script (option B) for you.

**B. Run the setup script yourself.** It creates the `qa-workspace` folder,
installs playwright-cli and its skill files, downloads Chromium, and writes a
`.env.example`, a `.env` created from it, and a `.gitignore`. It's safe to re-run.

```bash
# macOS / Linux
bash ~/.claude/plugins/marketplaces/qa-tools/plugins/qa-agent/scripts/qa-setup.sh ./qa-workspace

# Any OS (on Windows, replace ~ with %USERPROFILE%)
node ~/.claude/plugins/marketplaces/qa-tools/plugins/qa-agent/scripts/qa-setup.mjs ./qa-workspace
```

**C. Install manually.**

```bash
npm install -g @playwright/cli@latest
playwright-cli install --skills
playwright-cli install-browser chromium
```

### Step 4 (optional): Connect Jira

Create a `.env` file in the folder you run Claude from. If you ran the setup
script, it already created `qa-workspace/.env`: fill that in, or copy it to the
folder you run Claude from.

```bash
# Jira Cloud
JIRA_BASE_URL=https://your-org.atlassian.net
JIRA_EMAIL=you@example.com
JIRA_API_TOKEN=your-token

# Jira Data Center / Server: use a personal access token instead
# JIRA_PAT=your-token
```

Create a Cloud token at
[id.atlassian.com → Security → API tokens](https://id.atlassian.com/manage-profile/security/api-tokens).
Then check the connection from the same folder:

```bash
python3 ~/.claude/plugins/marketplaces/qa-tools/plugins/qa-agent/scripts/jira_client.py check
```

> **Never commit `.env`.** It holds your token. The setup script's
> `.gitignore` already excludes it.

### Step 5: Try it

Start Claude Code (`claude`) in your working folder and ask in plain English.
You never have to name a skill:

```
analyze TICKET-123 and tell me what to test
run the login test cases on https://staging.example.com
test the POST /orders endpoint against this spec
file a bug for the failing checkout case
write the test report
draft a commit message for my changes
```

## What qa-agent does

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-analyze` | "analyze TICKET-123", "what should I test" | Test plan, traceability matrix, open questions |
| `qa-test-ui` | "run these on staging", "reproduce this bug" | playwright-cli run + page snapshots, screenshots, console, network |
| `qa-test-api` | "test this endpoint" | Recorded request/response evidence per check |
| `qa-bug` | "file a bug", "what severity is this" | Structured bug report, filed to Jira on approval |
| `qa-report` | "write the test report" | Self-contained HTML or Markdown report |
| `qa-jira` | "pull up TICKET-123", "file it" | Ticket reads, bug creation, comments, attachments |
| `qa-sprint` | "show the sprint tickets", "sprint review" | Sprint table with my assignments and QA work, and what needs action |

A typical cycle is **analyze → test (UI or API) → file bugs → report**.

Full documentation: [`plugins/qa-agent/README.md`](plugins/qa-agent/README.md).

## What qa-loop does

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-changes` | "retest KEY", "what changed on KEY", "what's still open" | Comments, status and AC changes since your last comment (with a diff); unposted drafts and unrestored test data |
| `qa-ledger` | "did you restore everything?" | A record of every test-data change, a restore check and the report's Test data lines |
| `qa-browser` | "the OTP is in yopmail", "wait for the session to expire" | Tab guard, yopmail code reader, toast recorder, waits, deploy-error check |
| `qa-comment` | "draft only the issues with steps", "comment it" | Template drafts, a lint check (no ticket keys, links, braces, secrets), posting after your OK, saved posted copies, comment edits |
| `qa-perms` | "test the role permissions", "which account am I?" | A sign-in preflight, an API permission matrix and a two-account compare |
| `qa-results` | "test KEY and give a report" | One results file checked by guardrails, rendered into both the report and the Jira draft |
| `qa-decisions` | "this is expected", "fix this in another ticket" | Decisions that later reports respect |

Needs qa-agent installed (it reuses its Jira client and `.env`).

Full documentation: [`plugins/qa-loop/README.md`](plugins/qa-loop/README.md).

## What qa-annotate does

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-mark` | "mark the failure on the screenshot", "blur the email in this shot" | `<shot>.marked.png`: box and numbered reason on the failing element, Expected / Actual banner, blurred personal data |
| `qa-mark-run` | "mark all the failures for PROJ-12" | Marked copies for every failing screenshot in a run or ticket, and what's still unmarked |

Needs qa-agent installed (playwright-cli and its case records). The original
screenshot is never changed.

Full documentation: [`plugins/qa-annotate/README.md`](plugins/qa-annotate/README.md).

## What qa-suite does

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-smoke` | "smoke test staging", "is the new build OK?" | One PASS or FAIL answer for the critical paths |
| `qa-regress` | "what should I retest for this PR?" | Cases to rerun with reasons, changed areas without a case, comparison with the last run |
| `qa-release` | "are we ready to release?" | GO, GO WITH CONDITIONS or NO-GO, with blockers and gaps |

Full documentation: [`plugins/qa-suite/README.md`](plugins/qa-suite/README.md).

## What qa-checks does

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-a11y` | "check accessibility on checkout" | WCAG findings, keyboard walk, 320 px check |
| `qa-explore` | "try to break the checkout" | A time-boxed session with notes and confirmed bugs |
| `qa-visual` | "did the UI change?", "does this match Figma?" | A picture of the differences, layouts at four widths |
| `qa-security` | "security check on staging" | Safe checks of an app you own or may test |
| `qa-data` | "generate 50 users", "mask this export" | Records, edge values, upload files, masked copies |

Full documentation: [`plugins/qa-checks/README.md`](plugins/qa-checks/README.md).

## What qa-perf and qa-mobile do

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-perf` | "is the dashboard slow?", "load test the API" | Page speed, or a k6 run judged against agreed limits |
| `qa-mobile` | "test the Android app" | Recorded checks on a device or emulator |

Full documentation: [`plugins/qa-perf/README.md`](plugins/qa-perf/README.md) and
[`plugins/qa-mobile/README.md`](plugins/qa-mobile/README.md).

## Which skill for which job

| If you want to | Use | Not |
| --- | --- | --- |
| Run written test cases | `qa-test-ui` | `qa-explore`, which has no script |
| Retest feedback on a ticket | `qa-changes` | `qa-regress`, which starts from a code change |
| Report one ticket or test cycle | `qa-report`, `qa-results` | `qa-release`, which covers a whole release |
| Check every role's permissions | `qa-perms` | `qa-security`, which looks for general weaknesses |
| Track and restore changed settings | `qa-ledger` | `qa-data`, which creates and masks data |
| Mark a known failure on a screenshot | `qa-mark` | `qa-visual`, which finds differences |
| Pick one locator | `pw-locators` | `pw-heal`, which works on failing test runs |

## What git-agent does

| Skill | Say | Produces |
| --- | --- | --- |
| `commit-draft` | "draft a commit", "write a commit message for these changes" | A draft commit title + description in the repo's style, a note on what is / isn't staged, and a split recommendation if the changes are unrelated |

It reads the working-tree diff and recent commit history, then matches the
project's convention (Conventional Commits or plain, scope tags, trailers).
It stops at the draft: nothing is staged, committed, or pushed until you
explicitly say so. Run it from inside a git repository.

Full documentation: [`plugins/git-agent/README.md`](plugins/git-agent/README.md).

## What pw-setup-agent does

| Skill | Say | Produces |
| --- | --- | --- |
| `pw-setup` | "set up Playwright with TypeScript" | A test project at the repo root, adopting and amending what is already there, with config, page objects, fixtures, typed test data, `.env` and lint rules |
| `pw-check` | "check my Playwright setup" | A structure and conventions report (also `npm run check` in the project) |
| `pw-page-objects` | "add a page object for the settings page" | Page objects and fixtures that follow the project conventions |
| `pw-locators` | "which locator should I use" | Role- and label-based locators instead of CSS or XPath |
| `pw-login` | "sign me in for the tests" | A saved Google sign-in session for the tests |
| `pw-heal` | "fix the failing tests", "find the flaky tests" | App bug or bad test for each failure, repaired test code, proof |
| `pw-core-config` | "add Firefox", "change the base URL" | Changes to `playwright.config.ts` and `.env` |

It writes spec files. To drive a browser by hand without writing code, use
qa-agent's `qa-test-ui`.

Full documentation: [`plugins/pw-setup-agent/README.md`](plugins/pw-setup-agent/README.md).

## Updating

Updates install automatically by default. To update now:

```
/plugin marketplace update
/plugin update qa-agent@qa-tools
/plugin update qa-loop@qa-tools
/plugin update qa-annotate@qa-tools
/plugin update qa-suite@qa-tools
/plugin update qa-checks@qa-tools
/plugin update qa-perf@qa-tools
/plugin update qa-mobile@qa-tools
/plugin update git-agent@qa-tools
/plugin update pw-setup-agent@qa-tools
```

## Troubleshooting

| Problem | Fix |
| --- | --- |
| Skills don't trigger | Restart Claude Code after installing. Check with `/plugin` that the plugins are enabled. |
| `qa-setup.sh: No such file or directory` | Install the plugin first (Step 2). The script lives in `~/.claude/plugins/marketplaces/qa-tools/...`, not in your project. |
| `node is not installed` / `Node 18+ required` | Install Node.js 18+ from [nodejs.org](https://nodejs.org), then re-run the setup. |
| Global npm install fails (permissions) | The setup script falls back to installing playwright-cli inside the workspace. Use `npx playwright-cli`. |
| Chromium download fails behind a proxy | Set `HTTPS_PROXY` and re-run the setup script. |
| `JIRA_BASE_URL is not set` | Run from the folder that contains your `.env`, or export the variables in your shell. |
| Private fork of this repo | Replace `faizulcse` with your GitHub username. Claude Code uses your existing git credentials. |

## For maintainers: releasing an update

1. Edit files under `plugins/<plugin>/`.
2. Bump `version` in **both** `plugins/<plugin>/.claude-plugin/plugin.json` and
   the matching entry in `.claude-plugin/marketplace.json`. Installed copies
   only update when the marketplace entry's version changes.
3. Commit and push.

Tag releases if you want people to pin one: `/plugin marketplace add owner/repo@v0.9.0`.

## Versions

Marketplace (`qa-tools`): **0.10.0**

| Plugin | Version | Changelog |
| --- | --- | --- |
| qa-agent | 0.9.0 | [`plugins/qa-agent/CHANGELOG.md`](plugins/qa-agent/CHANGELOG.md) |
| qa-loop | 0.2.1 | [`plugins/qa-loop/CHANGELOG.md`](plugins/qa-loop/CHANGELOG.md) |
| qa-annotate | 0.2.1 | [`plugins/qa-annotate/CHANGELOG.md`](plugins/qa-annotate/CHANGELOG.md) |
| qa-suite | 0.1.0 | [`plugins/qa-suite/CHANGELOG.md`](plugins/qa-suite/CHANGELOG.md) |
| qa-checks | 0.1.0 | [`plugins/qa-checks/CHANGELOG.md`](plugins/qa-checks/CHANGELOG.md) |
| qa-perf | 0.1.0 | [`plugins/qa-perf/CHANGELOG.md`](plugins/qa-perf/CHANGELOG.md) |
| qa-mobile | 0.1.0 | [`plugins/qa-mobile/CHANGELOG.md`](plugins/qa-mobile/CHANGELOG.md) |
| git-agent | 0.1.1 | [`plugins/git-agent/CHANGELOG.md`](plugins/git-agent/CHANGELOG.md) |
| pw-setup-agent | 0.4.0 | [`plugins/pw-setup-agent/CHANGELOG.md`](plugins/pw-setup-agent/CHANGELOG.md) |

## License

MIT. See [LICENSE](LICENSE).
