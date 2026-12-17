const base = (process.env.LOADTEST_URL || 'https://execucern-firewall-production.up.railway.app').replace(/\/$/, '');
const total = Number(process.env.LOADTEST_REQUESTS || 240);
const concurrency = Math.min(Number(process.env.LOADTEST_CONCURRENCY || 20), total);
const paths = ['/health.txt', '/api/health', '/api/products', '/'];
const samples = [];
let completed = 0;
let failures = 0;
let next = 0;

async function hit(path) {
  const started = performance.now();
  try {
    const response = await fetch(`${base}${path}`, { signal: AbortSignal.timeout(10_000) });
    await response.arrayBuffer();
    const duration = performance.now() - started;
    samples.push(duration);
    if (!response.ok) failures += 1;
  } catch {
    samples.push(performance.now() - started);
    failures += 1;
  } finally {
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
samples.sort((a, b) => a - b);
const percentile = (value) => samples[Math.min(samples.length - 1, Math.floor(samples.length * value))];
const elapsed = Date.now() - started;
const report = {
  url: base,
  requests: total,
  concurrency,
  completed,
  failures,
  errorRate: Number((failures / total).toFixed(4)),
  elapsedMs: elapsed,
  throughputPerSecond: Number((total / (elapsed / 1000)).toFixed(2)),
  p50Ms: Number(percentile(0.50).toFixed(2)),
  p95Ms: Number(percentile(0.95).toFixed(2)),
  p99Ms: Number(percentile(0.99).toFixed(2)),
};
console.log(JSON.stringify(report, null, 2));
if (failures > 0) process.exitCode = 1;
