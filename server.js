import http from 'node:http';
import { createHash, createHmac, randomBytes, timingSafeEqual } from 'node:crypto';
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { dirname, extname, join, normalize } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const projectRoot = fileURLToPath(new URL('.', import.meta.url));
const publicRoot = join(projectRoot, 'public');
const types = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
};
const MAX_BODY_BYTES = 64 * 1024;
const DATA_DIR = process.env.DATA_DIR ? normalize(process.env.DATA_DIR) : null;
const storeFile = DATA_DIR ? join(DATA_DIR, 'store.json') : null;
const signingSecret = process.env.CONSOLE_SIGNING_SECRET || randomBytes(32).toString('hex');
const signingMode = process.env.CONSOLE_SIGNING_SECRET ? 'configured' : 'ephemeral';
let persistenceQueue = Promise.resolve();

const products = [
  {
    id: 'execution-guard',
    code: 'EX-01',
    name: 'Execution Guard',
    status: 'available',
    description: 'A model-agnostic pre-execution boundary for tool calls. Default-deny unknown actions and hold consequential calls for exact approval.',
    capabilities: ['ALLOW / BLOCK / ESCALATE', 'exact-argument approval', 'redacted audit events'],
    cta: 'Open console',
    target: '#console',
  },
  {
    id: 'authority-layer',
    code: 'KO-02',
    name: 'Authority Layer',
    status: 'reference',
    description: 'Korako-native authority primitives for bounded delegation, revocation epochs, data scopes, call limits, and distinct resource budgets.',
    capabilities: ['bounded delegation', 'cross-flow revocation plan', 'token / cost / energy accounting'],
    cta: 'Read trust model',
    target: '#trust',
  },
  {
    id: 'dlp-overlay',
    code: 'DL-03',
    name: 'DLP Overlay',
    status: 'experimental',
    description: 'An optional content signal for embedded secrets and high-entropy payloads. It complements policy; it does not replace policy.',
    capabilities: ['custom regex patterns', 'entropy signal', 'heuristic disclosure'],
    cta: 'Test a signal',
    target: '#console',
  },
];

const defaultStore = { version: 1, partnershipBriefs: [] };
let store = structuredClone(defaultStore);
let persistence = DATA_DIR ? 'file' : 'memory';

function json(response, status, payload) {
  const duration = response.__requestStartedAt ? performance.now() - response.__requestStartedAt : 0;
  response.setHeader('Server-Timing', `app;dur=${duration.toFixed(1)}`);
  response.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
  });
  response.end(JSON.stringify(payload));
}

function cleanText(value, max = 240) {
  return typeof value === 'string' ? value.trim().replace(/[\u0000-\u001f\u007f]/g, '').slice(0, max) : '';
}

function canonical(value) {
  return JSON.stringify(value, Object.keys(value).sort());
}

function signPayload(payload) {
  const encoded = Buffer.from(JSON.stringify(payload)).toString('base64url');
  const signature = createHmac('sha256', signingSecret).update(encoded).digest('base64url');
  return { encoded, signature, receipt: `${encoded}.${signature}` };
}

function verifyReceipt(receipt) {
  if (typeof receipt !== 'string') return null;
  const [encoded, signature] = receipt.split('.');
  if (!encoded || !signature || signature.length > 256) return null;
  const expected = createHmac('sha256', signingSecret).update(encoded).digest('base64url');
  const left = Buffer.from(signature);
  const right = Buffer.from(expected);
  if (left.length !== right.length || !timingSafeEqual(left, right)) return null;
  try {
    const payload = JSON.parse(Buffer.from(encoded, 'base64url').toString('utf8'));
    if (!payload.expiresAt || Date.now() > payload.expiresAt) return null;
    return payload;
  } catch {
    return null;
  }
}

async function loadStore() {
  if (!storeFile) return;
  try {
    const raw = await readFile(storeFile, 'utf8');
    const parsed = JSON.parse(raw);
    if (parsed?.version === 1 && Array.isArray(parsed.partnershipBriefs)) store = parsed;
  } catch (error) {
    if (error.code !== 'ENOENT') console.warn(`Store read skipped: ${error.message}`);
  }
}

async function persistStore() {
  if (!storeFile) return;
  persistenceQueue = persistenceQueue.then(async () => {
    try {
      await mkdir(dirname(storeFile), { recursive: true });
      const temporary = `${storeFile}.${process.pid}.${randomBytes(8).toString('hex')}.tmp`;
      await writeFile(temporary, JSON.stringify(store, null, 2), 'utf8');
      await rename(temporary, storeFile);
      persistence = 'file';
    } catch (error) {
      persistence = 'memory-fallback';
      console.warn(`Store write fell back to memory: ${error.message}`);
    }
  });
  return persistenceQueue;
}

async function readBody(request) {
  let size = 0;
  const chunks = [];
  for await (const chunk of request) {
    size += chunk.length;
    if (size > MAX_BODY_BYTES) throw Object.assign(new Error('Request body too large'), { statusCode: 413 });
    chunks.push(chunk);
  }
  if (!size) return {};
  try { return JSON.parse(Buffer.concat(chunks).toString('utf8')); }
  catch { throw Object.assign(new Error('Expected valid JSON'), { statusCode: 400 }); }
}

function requestId(prefix) {
  return `${prefix}_${randomBytes(8).toString('hex')}`;
}

async function api(request, response, pathname) {
  if (request.method === 'GET' && pathname === '/api/products') {
    return json(response, 200, { products, generatedAt: new Date().toISOString() });
  }
  if (request.method === 'GET' && pathname === '/api/health') {
    return json(response, 200, {
      ok: true,
      service: 'execucern-control-plane',
      persistence,
      signing: signingMode,
      products: products.length,
      partnershipBriefs: store.partnershipBriefs.length,
      now: new Date().toISOString(),
    });
  }
  if (request.method === 'POST' && pathname === '/api/console/sign') {
    const body = await readBody(request);
    const operator = cleanText(body.operator, 80);
    const authority = cleanText(body.authority, 120);
    const scope = cleanText(body.scope, 240);
    const expiresIn = Math.min(Math.max(Number(body.expiresIn || 900), 60), 86_400);
    if (!operator || !authority || !scope) return json(response, 422, { error: 'operator, authority, and scope are required' });
    const payload = {
      type: 'execucern.console.receipt',
      receiptId: requestId('sig'),
      operator,
      authority,
      scope,
      issuedAt: Date.now(),
      expiresAt: Date.now() + expiresIn * 1000,
    };
    const signed = signPayload(payload);
    return json(response, 201, { ok: true, ...payload, signature: signed.signature, receipt: signed.receipt, signing: signingMode });
  }
  if (request.method === 'POST' && pathname === '/api/console/verify') {
    const body = await readBody(request);
    const payload = verifyReceipt(body.receipt);
    return json(response, 200, payload ? { ok: true, valid: true, payload } : { ok: true, valid: false });
  }
  if (request.method === 'POST' && pathname === '/api/partnerships/brief') {
    const body = await readBody(request);
    const partner = cleanText(body.partner, 100);
    const email = cleanText(body.email, 160);
    const focus = cleanText(body.focus, 100);
    const model = cleanText(body.model, 80);
    const brief = cleanText(body.brief, 1_200);
    if (!partner || !email || !focus || !brief || !/^\S+@\S+\.\S+$/.test(email)) {
      return json(response, 422, { error: 'partner, valid email, focus, and brief are required' });
    }
    const createdAt = new Date().toISOString();
    const intake = { id: requestId('brief'), partner, email, focus, model, brief, createdAt, status: 'queued' };
    const signed = signPayload({ type: 'execucern.partnership.intake', ...intake, digest: createHash('sha256').update(canonical(intake)).digest('hex') });
    const record = { ...intake, receipt: signed.receipt, signature: signed.signature };
    store.partnershipBriefs.unshift(record);
    store.partnershipBriefs = store.partnershipBriefs.slice(0, 100);
    await persistStore();
    return json(response, 201, { ok: true, id: record.id, status: record.status, createdAt, receipt: record.receipt, signing: signingMode });
  }
  return json(response, 404, { error: 'API route not found' });
}

export function createServer() {
  return http.createServer(async (request, response) => {
    response.__requestStartedAt = performance.now();
    const pathname = new URL(request.url || '/', 'http://localhost').pathname;
    response.setHeader('X-Content-Type-Options', 'nosniff');
    response.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
    try {
      if (pathname.startsWith('/api/')) return await api(request, response, pathname);
      if (request.method !== 'GET' && request.method !== 'HEAD') return response.writeHead(405, { Allow: 'GET, HEAD' }).end('Method not allowed');
      const requested = pathname === '/' ? '/index.html' : pathname;
      const file = normalize(join(publicRoot, requested));
      if (!file.startsWith(publicRoot)) return response.writeHead(403).end('Forbidden');
      const body = await readFile(file);
      const duration = performance.now() - response.__requestStartedAt;
      response.setHeader('Server-Timing', `app;dur=${duration.toFixed(1)}`);
      response.writeHead(200, { 'Content-Type': types[extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
      if (request.method !== 'HEAD') response.end(body); else response.end();
    } catch (error) {
      if (error.statusCode) return json(response, error.statusCode, { error: error.message });
      if (error.code === 'ENOENT') return response.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' }).end('Not found');
      console.error(error);
      return json(response, 500, { error: 'Internal server error' });
    }
  });
}

export async function start(port = Number(process.env.PORT || 3000)) {
  await loadStore();
  const server = createServer();
  return new Promise((resolve) => server.listen(port, '0.0.0.0', () => {
    console.log(`Execucern control plane listening on ${port} (${signingMode} signing, ${persistence} persistence)`);
    resolve(server);
  }));
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) start();
