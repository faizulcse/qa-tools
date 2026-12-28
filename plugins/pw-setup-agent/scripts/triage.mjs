#!/usr/bin/env node
/**
 * triage.mjs - sort the failures of one or more Playwright JSON reports.
 *
 *   node triage.mjs REPORT.json [REPORT.json ...] [--json]
 *
 * Make reports with:  npx playwright test --reporter=json > run1.json
 * Several reports of the same code show which tests are flaky.
 *
 * Each test gets a verdict:
 *   failing   failed in every run
 *   flaky     both passed and failed on the same code (retries count)
 * and a hint from its error message. The hint says where to look first; it does
 * not decide whether the app or the test is wrong. Read-only.
 * Exit code: 0 nothing failed, 1 failures or flaky tests, 2 a report is unusable.
 */
import { readFileSync } from 'node:fs';
import { relative } from 'node:path';

const args = process.argv.slice(2);
const asJson = args.includes('--json');
const files = args.filter((a) => !a.startsWith('--'));

function die(message) {
  console.error(`ERROR: ${message}`);
  process.exit(2);
}

if (args.includes('--help') || !files.length) {
  console.log(readFileSync(new URL(import.meta.url), 'utf8').split('*/')[0].replace(/^#!.*\n\/\*\*\n|^ \* ?/gm, ''));
  process.exit(files.length || args.includes('--help') ? 0 : 2);
}

// First match wins, so specific causes come before general ones.
const HINTS = [
  ['environment', /ERR_CONNECTION|ECONNREFUSED|ENOTFOUND|ERR_NAME_NOT_RESOLVED|ERR_INTERNET|ERR_CERT|ERR_SSL|socket hang up/i, 'the app or a service could not be reached'],
  ['environment', /Executable doesn't exist|browserType\.launch|Host system is missing/i, 'the browser is missing or did not start'],
  ['crash', /Target (page, context or browser|closed)|Page crashed|has been closed/i, 'the page or browser closed during the test'],
  ['locator-many', /strict mode violation/i, 'the locator matches several elements'],
  ['blocked', /intercepts pointer events|element is not (enabled|stable)|outside of the viewport/i, 'something covers or disables the element'],
  ['visual', /toHaveScreenshot|toMatchSnapshot|toMatchAriaSnapshot|Screenshot comparison failed/i, 'the saved snapshot differs'],
  ['locator-none', /element\(s\) not found|Received:?\s*<element/i, 'the element was not found: renamed, moved, or never shown'],
  ['assertion', /expect\(/i, 'the page showed something else than expected'],
  ['locator-none', /waiting for (locator|getBy|get_by)/i, 'the action never found its element'],
  ['timeout', /Test timeout of|Timeout .*exceeded|TimeoutError/i, 'something took too long'],
  ['test-code', /ReferenceError|TypeError|SyntaxError|Cannot find module|is not a function/i, 'the test code itself failed'],
];

// eslint-disable-next-line no-control-regex
const clean = (s) => String(s ?? '').replace(/\x1b\[[0-9;?]*[A-Za-z]/g, '');

// Playwright adds the neighbouring source lines to a message; they are not part of the error.
const withoutCode = (s) => s.split('\n').filter((l) => !/^\s*(>\s*)?(\d+\s*)?\|/.test(l)).join('\n');

function hintFor(message) {
  const hit = HINTS.find(([, re]) => re.test(message));
  return hit ? { kind: hit[0], hint: hit[2] } : { kind: 'unknown', hint: 'read the error' };
}

/** One line that is equal for failures with the same cause. */
function signature(message) {
  const lines = clean(message).split('\n').map((l) => l.trim()).filter(Boolean);
  const locator = lines.find((l) => /^Locator:|waiting for (locator|getBy)/.test(l)) ?? '';
  return `${lines[0] ?? ''} ${locator}`.replace(/\d+(\.\d+)?m?s\b/g, 'N ms').replace(/[0-9a-f]{8}-[0-9a-f-]{27}/gi, 'ID').trim().slice(0, 220);
}

const tests = new Map();
const problems = [];
const cwd = process.cwd();

for (const file of files) {
  let report;
  try {
    const raw = readFileSync(file);
    // PowerShell 5 writes ">" output as UTF-16
    const text = raw[0] === 0xff && raw[1] === 0xfe ? raw.toString('utf16le') : raw.toString('utf8');
    const start = text.search(/^\s*\{/m); // npm or a global setup may print lines first
    report = JSON.parse(text.slice(Math.max(start, 0)).replace(/^\uFEFF/, ''));
  } catch (e) {
    die(`cannot read ${file}: ${e.message}`);
  }
  if (!Array.isArray(report.suites)) die(`${file} is not a Playwright JSON report`);
  const rootDir = report.config?.rootDir ?? '';
  for (const e of report.errors ?? []) problems.push({ report: file, message: clean(e.message).split('\n')[0] });

  const walk = (suite, trail) => {
    for (const spec of suite.specs ?? []) {
      for (const t of spec.tests ?? []) {
        const id = [spec.file, ...trail, spec.title, t.projectName].join(' › ');
        const row = tests.get(id) ?? {
          title: [...trail, spec.title].filter(Boolean).join(' › '),
          project: t.projectName, file: spec.file, line: spec.line, rootDir,
          passed: 0, failed: 0, runs: 0, errors: [], artifacts: [],
        };
        const results = (t.results ?? []).filter((r) => r.status !== 'skipped');
        if (results.length) row.runs += 1;
        for (const r of results) {
          // a test marked test.fail() is expected to fail
          const good = r.status === (t.expectedStatus ?? 'passed');
          if (good) { row.passed += 1; continue; }
          row.failed += 1;
          const list = r.errors?.length ? r.errors : r.error ? [r.error] : [];
          const message = withoutCode(clean(list.map((x) => x.message ?? x.value ?? '').join('\n'))) ||
            (r.status === 'passed' ? 'passed, but it is marked test.fail()' : `ended as ${r.status}`);
          row.errors.push({ message, location: list.find((x) => x.location)?.location ?? null });
          row.artifacts.push(...(r.attachments ?? []).filter((a) => a.path).map((a) => a.path));
        }
        tests.set(id, row);
      }
    }
    for (const s of suite.suites ?? []) walk(s, s.title === s.file ? trail : [...trail, s.title]);
  };
  for (const s of report.suites) walk(s, []);
}

const bad = [...tests.values()].filter((t) => t.failed).map((t) => {
  const last = t.errors.at(-1);
  return {
    title: t.title, project: t.project, file: t.file, line: t.line,
    verdict: t.passed ? 'flaky' : 'failing',
    passed: t.passed, failed: t.failed, runs: t.runs,
    ...hintFor(last.message),
    signature: signature(last.message),
    differentErrors: new Set(t.errors.map((e) => signature(e.message))).size,
    at: last.location ? `${relative(cwd, last.location.file).replaceAll('\\', '/')}:${last.location.line}` : null,
    message: last.message.slice(0, 1500),
    artifacts: [...new Set(t.artifacts)],
  };
});

const bySignature = new Map();
for (const t of bad) bySignature.set(t.signature, [...(bySignature.get(t.signature) ?? []), t]);
const groups = [...bySignature].map(([sig, list]) => ({ signature: sig, kind: list[0].kind, hint: list[0].hint, tests: list }))
  .sort((a, b) => b.tests.length - a.tests.length);
const failing = bad.filter((t) => t.verdict === 'failing').length;
const summary = { reports: files.length, tests: tests.size, failing, flaky: bad.length - failing, notRun: [...tests.values()].filter((t) => !t.runs).length };

if (asJson) {
  console.log(JSON.stringify({ summary, problems, groups }, null, 2));
} else {
  console.log(`${summary.tests} test(s) in ${files.length} report(s): ${failing} failing, ${summary.flaky} flaky, ${summary.notRun} not run`);
  for (const p of problems) console.log(`\nProblem in the run itself (${p.report}): ${p.message}`);
  for (const g of groups) {
    console.log(`\n[${g.kind}] ${g.hint}\n  ${g.signature}`);
    for (const t of g.tests) {
      console.log(`  - ${t.verdict}: ${t.title}${t.project ? ` [${t.project}]` : ''} (${t.file}:${t.line}), failed ${t.failed} of ${t.failed + t.passed} attempt(s)`);
      if (t.at) console.log(`      error at ${t.at}`);
      if (t.differentErrors > 1) console.log(`      ${t.differentErrors} different errors: look at each run`);
      for (const a of t.artifacts.slice(0, 4)) console.log(`      ${relative(cwd, a).replaceAll('\\', '/')}`);
    }
  }
  if (files.length === 1 && failing) console.log('\nOne report cannot show whether a failing test is flaky. Repeat it: npx playwright test <file> --repeat-each=5 --reporter=json');
}
process.exitCode = bad.length || problems.length ? 1 : 0;
