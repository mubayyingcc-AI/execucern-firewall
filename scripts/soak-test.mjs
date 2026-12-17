import { mkdtemp, readFile, rm, stat } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawn } from 'node:child_process';

const root = new URL('..', import.meta.url).pathname;
const durationSeconds = Number(process.env.SOAK_DURATION_SECONDS || 7_200);
const intervalMs = Number(process.env.SOAK_INTERVAL_MS || 10_000);
const concurrency = Number(process.env.SOAK_CONCURRENCY || 12);
const writesPerInterval = Number(process.env.SOAK_WRITES_PER_INTERVAL || 4);
const port = 4300 + Math.floor(Math.random() * 400);
const base = `http://127.0.0.1:${port}`;
const dataDir = await mkdtemp(join(tmpdir(), 'execucern-soak-'));
const storeFile = join(dataDir, 'store.json');
let server;
let writes = 0;
let reads = 0;
let failures = 0;
let maxRssBytes = 0;
let minRssBytes = Number.POSITIVE_INFINITY;
let lastCount = 0;

function startServer() {
  const child = spawn(process.execPath, ['server.js'], {
    cwd: root,
    env: { ...process.env, PORT: String(port), DATA_DIR: dataDir, CONSOLE_SIGNING_SECRET: 'local-soak-test-secret' },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  child.stdout.on('data', (chunk) => process.stdout.write(`[server] ${chunk}`));
  child.stderr.on('data', (chunk) => process.stderr.write(`[server:error] ${chunk}`));
  return child;
}

async function waitForHealth() {
  for (let attempt = 0; attempt < 50; attempt += 1) {
    try {
      const response = await fetch(`${base}/api/health`);
      if (response.ok) return response.json();
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error('soak server did not become ready');
}

async function getRssBytes() {
  try {
    const status = await readFile(`/proc/${server.pid}/status`, 'utf8');
    const match = /^VmRSS:\s+(\d+) kB$/m.exec(status);
    return match ? Number(match[1]) * 1024 : 0;
  } catch {
    return 0;
  }
}

async function request(path, options) {
  try {
    const response = await fetch(`${base}${path}`, options);
    await response.arrayBuffer();
    if (!response.ok) failures += 1;
    return response;
  } catch {
    failures += 1;
    return null;
  }
}

async function writeBrief(index) {
  const response = await request('/api/partnerships/brief', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({
      partner: `Soak Partner ${index}`,
      email: `soak-${index}@example.invalid`,
      focus: 'long-running persistence',
      model: 'local soak test',
      brief: `Synthetic local-only soak write ${index}.`,
    }),
  });
  if (response?.ok) writes += 1;
}

async function readHealth() {
  let health;
  try {
    const response = await fetch(`${base}/api/health`);
    health = response.ok ? await response.json() : null;
  } catch {
    failures += 1;
    return;
  }
  if (!health || health.persistence !== 'file' || health.partnershipBriefs > 100) {
    throw new Error(`persistence invariant failed: ${JSON.stringify(health)}`);
  }
  lastCount = health.partnershipBriefs;
}

async function verifyStore() {
  const raw = await readFile(storeFile, 'utf8');
  const parsed = JSON.parse(raw);
  if (parsed.version !== 1 || !Array.isArray(parsed.partnershipBriefs) || parsed.partnershipBriefs.length > 100) {
    throw new Error(`store invariant failed: ${raw.slice(0, 200)}`);
  }
  const fileStats = await stat(storeFile);
  return { records: parsed.partnershipBriefs.length, bytes: fileStats.size };
}

async function runInterval(iteration) {
  let nextRead = 0;
  async function worker() {
    while (true) {
      const index = nextRead++;
      if (index >= concurrency) return;
      reads += 1;
      await request(['/health.txt', '/api/health', '/api/products', '/'][index % 4]);
    }
  }
  await Promise.all([
    ...Array.from({ length: concurrency }, worker),
    ...Array.from({ length: writesPerInterval }, (_, index) => writeBrief(iteration * writesPerInterval + index)),
  ]);
  await readHealth();
  const store = await verifyStore();
  const rss = await getRssBytes();
  if (rss) {
    maxRssBytes = Math.max(maxRssBytes, rss);
    minRssBytes = Math.min(minRssBytes, rss);
  }
  console.log(JSON.stringify({ iteration, elapsedSeconds: Math.round((Date.now() - startedAt) / 1000), reads, writes, failures, rssBytes: rss, storeRecords: store.records, storeBytes: store.bytes }));
}

const startedAt = Date.now();
try {
  server = startServer();
  await waitForHealth();
  const deadline = startedAt + durationSeconds * 1000;
  let iteration = 0;
  while (Date.now() < deadline) {
    iteration += 1;
    await runInterval(iteration);
    const remaining = deadline - Date.now();
    if (remaining > 0) await new Promise((resolve) => setTimeout(resolve, Math.min(intervalMs, remaining)));
  }
  await readHealth();
  const finalStore = await verifyStore();
  if (failures || lastCount > 100 || finalStore.records > 100) {
    throw new Error(`soak assertions failed: failures=${failures}, records=${finalStore.records}`);
  }
  console.log(JSON.stringify({ durationSeconds, concurrency, reads, writes, failures, minRssBytes, maxRssBytes, finalRecords: finalStore.records, finalStoreBytes: finalStore.bytes, retentionCapVerified: finalStore.records <= 100, restartDurability: 'verified separately by persistence:stress' }, null, 2));
} finally {
  if (server && !server.killed) server.kill('SIGTERM');
  await rm(dataDir, { recursive: true, force: true });
}
