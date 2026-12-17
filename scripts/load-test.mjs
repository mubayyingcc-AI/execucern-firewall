const base = (process.env.LOADTEST_URL || 'https://execucern-firewall-production.up.railway.app').replace(/\/$/, '');
const total = Number(process.env.LOADTEST_REQUESTS || 240);
const concurrency = Math.min(Number(process.env.LOADTEST_CONCURRENCY || 20), total);
const paths = ['/health.txt', '/api/health', '/api/products', '/'];
const metrics = Object.fromEntries(paths.map((path) => [path, {
  requests: 0,
  completed: 0,
  failures: 0,
  active: 0,
  peakConcurrency: 0,
  samples: [],
  serverTimingSamples: [],
}]));
let completed = 0;
let failures = 0;
let next = 0;
let active = 0;
let peakConcurrency = 0;

function percentile(samples, value) {
  if (!samples.length) return null;
  return Number(samples[Math.min(samples.length - 1, Math.floor(samples.length * value))].toFixed(2));
}

function parseAppServerTiming(value) {
  const match = /(?:^|,)\s*app;dur=([0-9.]+)/.exec(value || '');
  return match ? Number(match[1]) : null;
}

async function hit(path) {
  const endpoint = metrics[path];
  endpoint.requests += 1;
  endpoint.active += 1;
  active += 1;
  endpoint.peakConcurrency = Math.max(endpoint.peakConcurrency, endpoint.active);
  peakConcurrency = Math.max(peakConcurrency, active);
  const started = performance.now();
  try {
    const response = await fetch(`${base}${path}`, { signal: AbortSignal.timeout(10_000) });
    await response.arrayBuffer();
    const duration = performance.now() - started;
    endpoint.samples.push(duration);
    const serverTiming = parseAppServerTiming(response.headers.get('server-timing'));
    if (serverTiming !== null) endpoint.serverTimingSamples.push(serverTiming);
    if (!response.ok) {
      endpoint.failures += 1;
      failures += 1;
    }
  } catch {
    endpoint.samples.push(performance.now() - started);
    endpoint.failures += 1;
    failures += 1;
  } finally {
    endpoint.completed += 1;
    endpoint.active -= 1;
    active -= 1;
    completed += 1;
  }
}

async function worker() {
  while (true) {
    const index = next++;
    if (index >= total) return;
    await hit(paths[index % paths.length]);
  }
}

const started = Date.now();
await Promise.all(Array.from({ length: concurrency }, worker));
const elapsed = Date.now() - started;
const endpoints = {};
for (const [path, endpoint] of Object.entries(metrics)) {
  endpoint.samples.sort((a, b) => a - b);
  endpoint.serverTimingSamples.sort((a, b) => a - b);
  endpoints[path] = {
    requests: endpoint.requests,
    completed: endpoint.completed,
    failures: endpoint.failures,
    errorRate: Number((endpoint.failures / endpoint.requests).toFixed(4)),
    peakConcurrency: endpoint.peakConcurrency,
    p50Ms: percentile(endpoint.samples, 0.50),
    p95Ms: percentile(endpoint.samples, 0.95),
    p99Ms: percentile(endpoint.samples, 0.99),
    serverTimingAppP50Ms: percentile(endpoint.serverTimingSamples, 0.50),
    serverTimingAppP95Ms: percentile(endpoint.serverTimingSamples, 0.95),
    serverTimingAppP99Ms: percentile(endpoint.serverTimingSamples, 0.99),
  };
}

const report = {
  url: base,
  requests: total,
  concurrency,
  observedPeakConcurrency: peakConcurrency,
  completed,
  failures,
  errorRate: Number((failures / total).toFixed(4)),
  elapsedMs: elapsed,
  throughputPerSecond: Number((total / (elapsed / 1000)).toFixed(2)),
  p50Ms: percentile(Object.values(metrics).flatMap((entry) => entry.samples).sort((a, b) => a - b), 0.50),
  p95Ms: percentile(Object.values(metrics).flatMap((entry) => entry.samples).sort((a, b) => a - b), 0.95),
  p99Ms: percentile(Object.values(metrics).flatMap((entry) => entry.samples).sort((a, b) => a - b), 0.99),
  endpoints,
};
console.log(JSON.stringify(report, null, 2));
if (failures > 0) process.exitCode = 1;
