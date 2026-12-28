# Changelog

## 0.9.0

- "Create a Jira bug" now goes to `qa-bug` only, which writes the report first and
  then files it through `qa-jira`.
- **`qa-analyze` can review a story before development:** a review-only mode that
  stops before test cases and answers Ready, Ready with questions or Not ready.
- **`qa-test-api` covers request chains:** create, read back, clean up, with an
  example.
- **Clear borders with the new plugins:** open-ended exploration goes to
  `qa-explore` (qa-checks) and release decisions to `qa-release` (qa-suite) when
  they are installed.
- **Works on Windows with any language.** Files, output and `playwright-cli`
  results are read and written as UTF-8. Before, characters such as ✅ or é could
  stop a script with `UnicodeEncodeError` on Windows.
- `.env`, description and comment files saved with a byte order mark are read
  correctly.

## 0.8.0

- **Marked screenshots from qa-annotate.** When the qa-annotate plugin is
  installed, `qa-test-ui` marks each failed check's screenshot right after
  the check (instead of `highlight`), `qa-bug` attaches the marked copy, and
  `qa-report` marks the run before building the report. Without qa-annotate
  nothing changes.
- **`build_report.py` embeds `<name>.marked.png`** in place of a screenshot
  when a marked copy exists next to it, captioned "(marked)".

## 0.7.0

- **Sprint ticket review.** New `qa-sprint` skill and
  `templates/sprint-review.md`: the sprint's tickets in one table - key,
  title, status, assignee, whether each is assigned to me now or was earlier,
  and my QA work (my comment dates, QA report files, and comment drafts not yet
  posted) - then a summary of what needs action and one next step. Read-only.
  Works with any project and workflow: project, labels, status order, QA
  statuses and file names are settings.
- **`jira_client.py sprint`** gathers it in one call: the sprint search
  (optionally filtered by labels, matched case-insensitively), the sprint name
  from the sprint field, the assignee changelog and my comments per ticket,
  and the files in `docs/<KEY>/`. Without a status order it lists QA statuses
  first, then by status category; QA statuses default to names containing
  test, qa, review or verif. `--json` for the skill, a ready Markdown table
  without it. Every flag has a `.env` default (`JIRA_SPRINT_PROJECT`,
  `JIRA_SPRINT_LABELS`, `JIRA_SPRINT_STATUS_ORDER`, `JIRA_SPRINT_QA_STATUSES`,
  `JIRA_SPRINT_DOCS_DIR`, `JIRA_SPRINT_REPORT_FILES`,
  `JIRA_SPRINT_DRAFT_FILE`). Jira Cloud only.
- **No link card in comment headings.** `jira_client.py comment` removes the
  ticket's own key from Markdown headings before posting (`## Retest: PROJ-12,
  Login` on PROJ-12 becomes `## Retest: Login`), since Jira renders the key as
  a link card to the ticket the comment is already on. It prints a `NOTE:` for
  each change, and for the own key mentioned elsewhere in the text, which is
  left as is. Keys of other tickets are not touched.
- **Setup lists the sprint settings.** `qa-setup.sh` and `qa-setup.mjs` add
  the main `JIRA_SPRINT_*` keys to `.env.example`, commented out with their
  defaults. An existing `.env.example` or `.env` is left unchanged, so older
  workspaces add the keys by hand.

## 0.6.1

- **`qa-setup.sh` creates `.env`** too, matching `qa-setup.mjs`: it copies
  `.env.example` to `.env` on the first run and leaves an existing `.env`
  unchanged. The READMEs no longer tell you to copy it by hand.

## 0.6.0

- **Jira comment template revised.** Template A reports earlier QA feedback as
  one table per feedback date (newest first) instead of a required Issues found
  section; Issues found, Questions, Recommendation and the report pointer are
  now optional. Tickets without ACs use the story requirement as AC1. Status
  icons add Fixed and Open, the verdict guide counts open earlier feedback,
  headings drop the ticket key, and the writing rules, formatting notes and
  posting checklist are updated to match.
- **`qa-setup.mjs` creates `.env`.** On first run it copies `.env.example` to
  `.env`; an existing `.env` is left unchanged. (`qa-setup.sh` still creates
  only `.env.example`.)

## 0.5.0

- **Jira comment template.** New `templates/jira-comment.md` with two comment
  shapes - Testing Summary (results per AC, totals, issues by S1-S4 severity)
  and Retest - plus status icons, a verdict guide, writing rules, Jira
  formatting notes, and a posting checklist. `qa-jira` and `qa-report` now use
  it when posting results to a ticket.

## 0.4.0

- **Removed the MCP server.** Deleted `.mcp.json` and the `mcpServers` manifest
  key. The plugin declares no MCP servers and needs no connectors; all Jira
  access goes through the bundled REST client.
- **First-run project context.** Before the first test in a working folder, the
  agent asks once — optionally — for the frontend and backend project paths,
  framework, test-id convention, API base URL, and contract file. Recorded in
  `.qa-agent/context.json` so it is never asked twice. Declining is remembered
  too. New `scripts/qa_context.py`.
- With source available, `qa-analyze` grounds requirements in the real
  validation code (disagreements become `Q-` items), `qa-test-api` reads the
  endpoint's serializer instead of trusting a stale spec, and `qa-bug` may cite
  a file and line — marked unverified unless the link was reproduced.
- **Jira search migrated to the v3 enhanced-search endpoint.** `search` and
  `duplicates` now call `/rest/api/3/search/jql` with `nextPageToken` cursor
  pagination (`/rest/api/2/search` was retired on Cloud). `search` paginates to
  `--max` at up to 100 per page; counts printed are what was fetched, since the
  endpoint returns no `total`. These two commands are Cloud-only — `/rest/api/3/`
  does not exist on Data Center.

  Known issue: `fields` still calls the classic
  `GET /rest/api/2/issue/createmeta`, which was removed on Jira Cloud in favour
  of `/issue/createmeta/{projectIdOrKey}/issuetypes`. Expect a 404 on Cloud.

## 0.3.0

- **playwright-cli is the only execution path.** Writing Playwright spec files
  or scripts to execute a case is now forbidden — no `npx playwright test`, no
  `page.*` through `run-code` as a substitute for a subcommand. Generating specs
  is a separate, opt-in task.
- **A page snapshot is saved at every step**, into the case evidence directory
  as `NN-<what-happened>.snapshot.md`, attached to the recorded case and
  rendered into the HTML report. `qa_record.py finish` warns when a case
  recorded none. Diffing two snapshots shows exactly what an action changed.
- Filtered playwright-cli's update banner out of recorded console evidence.

## 0.2.0

- Browser execution moved from a custom Playwright harness to **playwright-cli**
  and its official installed skills. `qa-harness.mjs` removed.
- New `scripts/qa_record.py` records steps, checks, and evidence, preserving the
  `result.json` contract that reporting and bug filing depend on.
- `build_report.py` also ingests `npx playwright test --reporter=json`, so a
  cycle mixing hand-driven cases with an existing suite produces one report.
- Cross-platform `qa-setup.mjs` alongside the bash setup script.

## 0.1.0

- Initial release: `qa-analyze`, `qa-test-ui`, `qa-test-api`, `qa-bug`,
  `qa-report`, `qa-jira`, with four reference files behind `qa-analyze`
  (test-design techniques, ambiguity checklist, coverage heuristics, risk
  scoring) and a zero-dependency Jira REST client.
