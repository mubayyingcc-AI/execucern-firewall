import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawn } from 'node:child_process';

const root = new URL('..', import.meta.url).pathname;
const requests = Number(process.env.STRESS_REQUESTS || 120);
const concurrency = Math.min(Number(process.env.STRESS_CONCURRENCY || 24), requests);
const retainedRecords = Math.min(requests, 100);
const dataDir = await mkdtemp(join(tmpdir(), 'execucern-persistence-'));
const port = 3900 + Math.floor(Math.random() * 500);
const base = `http://127.0.0.1:${port}`;

function startServer() {
  const child = spawn(process.execPath, ['server.js'], {
    cwd: root,
    env: { ...process.env, PORT: String(port), DATA_DIR: dataDir, CONSOLE_SIGNING_SECRET: 'local-stress-test-secret' },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  child.stdout.on('data', (chunk) => process.stdout.write(`[server] ${chunk}`));
  child.stderr.on('data', (chunk) => process.stderr.write(`[server:error] ${chunk}`));
  return child;
}

async function waitForHealth() {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    try {
      const response = await fetch(`${base}/api/health`);
      if (response.ok) return response.json();
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error('local stress server did not become ready');
}

async function post(index) {
  const response = await fetch(`${base}/api/partnerships/brief`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({
      partner: `Stress Partner ${index}`,
      email: `stress-${index}@example.invalid`,
      focus: 'atomic persistence',
      model: 'local stress test',
      brief: `Synthetic local-only write ${index} for concurrent JSON-store verification.`,
    }),
  });
  if (!response.ok) throw new Error(`write ${index} returned ${response.status}`);
  return response.json();
}

async function runConcurrentWrites() {
  let next = 0;
  const failures = [];
  async function worker() {
    while (true) {
      const index = next++;
      if (index >= requests) return;
      try { await post(index); } catch (error) { failures.push(`${index}: ${error.message}`); }
    }
  }
  await Promise.all(Array.from({ length: concurrency }, worker));
  if (failures.length) throw new Error(`write failures: ${failures.slice(0, 5).join('; ')}`);
}

let server;
let restarted;
try {
  server = startServer();
  await waitForHealth();
  await runConcurrentWrites();
  const storeFile = join(dataDir, 'store.json');
  const raw = await readFile(storeFile, 'utf8');
  const parsed = JSON.parse(raw);
  if (parsed.version !== 1 || parsed.partnershipBriefs.length !== retainedRecords) {
    throw new Error(`store count mismatch before restart: ${parsed.partnershipBriefs.length}`);
  }
  const before = await (await fetch(`${base}/api/health`)).json();
  if (before.persistence !== 'file' || before.partnershipBriefs !== retainedRecords) {
    throw new Error(`unexpected pre-restart health: ${JSON.stringify(before)}`);
  }
  server.kill('SIGTERM');
  await new Promise((resolve) => server.once('exit', resolve));
  restarted = startServer();
  const after = await waitForHealth();
  if (after.persistence !== 'file' || after.partnershipBriefs !== retainedRecords) {
    throw new Error(`unexpected post-restart health: ${JSON.stringify(after)}`);
  }
  console.log(JSON.stringify({ requests, concurrency, retainedRecords, persistence: after.persistence, partnershipBriefs: after.partnershipBriefs, restartDurability: true }, null, 2));
} finally {
  if (server && !server.killed) server.kill('SIGTERM');
  if (restarted && !restarted.killed) restarted.kill('SIGTERM');
  await rm(dataDir, { recursive: true, force: true });
}
