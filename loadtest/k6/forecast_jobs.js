import http from "k6/http";
import { check, sleep } from "k6";
import { Counter, Rate } from "k6/metrics";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";
const MOCK_URL = __ENV.MOCK_URL || "http://localhost:9000";
const VUS = Number(__ENV.VUS || 3);
const DURATION = __ENV.DURATION || "60s";
const WAIT_MIN = Number(__ENV.WAIT_MIN || 0.1);
const WAIT_MAX = Number(__ENV.WAIT_MAX || 0.5);

export const status202Count = new Counter("status_202_count");
export const status5xxRate = new Rate("status_5xx_rate");

export const options = {
  vus: VUS,
  duration: DURATION,
  // Ensure median, p95, and p99 are always computed and exported
  summaryTrendStats: ["avg", "min", "med", "p(90)", "p(95)", "p(99)", "max"],
  thresholds: {
    http_req_duration: ["p(95)<1000"],
    status_5xx_rate: ["rate==0"],
  },
};

function makeUniqueId(vu, iter) {
  const rand = Math.random().toString(16).slice(2, 10);
  return `${vu}-${iter}-${Date.now()}-${rand}`;
}

export function setup() {
  const res = http.post(`${MOCK_URL}/admin/reset`, null, { timeout: "5s" });
  if (res.status !== 200) {
    console.warn(`Warning: Mock Gemini reset returned HTTP ${res.status}`);
  } else {
    console.log("Reset Mock Gemini stats successfully before k6 run.");
  }
}

export default function () {
  const uid = makeUniqueId(__VU, __ITER);
  const payload = JSON.stringify({
    payload: `id=${uid} k6 load testing forecast demand for SKU-${uid}`,
  });

  const res = http.post(`${BASE_URL}/jobs`, payload, {
    headers: { "Content-Type": "application/json" },
    tags: { name: "POST /jobs" },
  });

  const is202 = res.status === 202;
  const is5xx = res.status >= 500;
  status5xxRate.add(is5xx);
  if (is202) {
    status202Count.add(1);
  }

  check(res, {
    "status is 202": (r) => r.status === 202,
    "body has job_id": (r) => {
      try {
        const body = r.json();
        return typeof body.job_id === "string" && body.job_id.length > 0;
      } catch (_) {
        return false;
      }
    },
  });

  const pause = WAIT_MIN + Math.random() * Math.max(0, WAIT_MAX - WAIT_MIN);
  sleep(pause);
}
