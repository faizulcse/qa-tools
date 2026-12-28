// k6 load test, created by qa_perf.py. Edit the marked part, then run it with:
//   qa_perf.py run <this file>
import http from 'k6/http';
import { check, group, sleep } from 'k6';

const BASE = __ENV.BASE_URL || '__BASE_URL__';

export const options = {
  scenarios: { __PROFILE__: __SCENARIO__ },
  thresholds: {
    http_req_duration: ['p(95)<__P95__'],
    http_req_failed: ['rate<__ERRORS__'],
    checks: ['rate>0.99'],
  },
  summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
};

// Secrets come from the environment, never from this file:
//   qa_perf.py run <file> --env TOKEN
const params = { headers: __ENV.TOKEN ? { Authorization: `Bearer ${__ENV.TOKEN}` } : {} };

export default function () {
  // ---- edit from here: the steps of one user -------------------------------
__STEPS__
  // ---- to here -------------------------------------------------------------
  sleep(1 + Math.random() * 2); // a person pauses between steps
}

export function handleSummary(data) {
  return __ENV.QA_PERF_OUT ? { [__ENV.QA_PERF_OUT]: JSON.stringify(data) } : {};
}
