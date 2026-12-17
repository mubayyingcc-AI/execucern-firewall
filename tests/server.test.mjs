import test from 'node:test';
import assert from 'node:assert/strict';
import { start } from '../server.js';

let server;
let base;

test.before(async () => {
  server = await start(0);
  const { port } = server.address();
  base = `http://127.0.0.1:${port}`;
});

test.after(async () => {
  await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
});

async function request(path, options) {
  const response = await fetch(`${base}${path}`, options);
  const body = await response.json();
  return { response, body };
}

test('health reports a live backend without exposing signing material', async () => {
  const { response, body } = await request('/api/health');
  assert.equal(response.status, 200);
  assert.match(response.headers.get('server-timing'), /app;dur=/);
  assert.equal(body.ok, true);
  assert.equal(body.service, 'execucern-control-plane');
  assert.ok(['configured', 'ephemeral'].includes(body.signing));
  assert.equal('secret' in body, false);
});

test('product catalog is server-backed', async () => {
  const { response, body } = await request('/api/products');
  assert.equal(response.status, 200);
  assert.equal(body.products.length, 3);
  assert.equal(body.products[0].id, 'execution-guard');
});

test('console receipt can be signed and verified', async () => {
  const signed = await request('/api/console/sign', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ operator: 'owner-1', authority: 'tool:refund', scope: 'order:ord_1842', expiresIn: 900 }),
  });
  assert.equal(signed.response.status, 201);
  assert.match(signed.body.receipt, /^.+\..+$/);
  const verified = await request('/api/console/verify', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ receipt: signed.body.receipt }),
  });
  assert.deepEqual(verified.body.valid, true);
  assert.equal(verified.body.payload.operator, 'owner-1');
});

test('partnership brief validates and returns a signed intake receipt', async () => {
  const result = await request('/api/partnerships/brief', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ partner: 'Northstar Labs', email: 'team@northstar.example', focus: 'agent platforms', model: 'design partner', brief: 'We want to test bounded authority around customer-support tools.' }),
  });
  assert.equal(result.response.status, 201);
  assert.match(result.body.id, /^brief_/);
  assert.equal(result.body.status, 'queued');
  assert.match(result.body.receipt, /^.+\..+$/);
});

test('invalid partnership input fails closed', async () => {
  const { response, body } = await request('/api/partnerships/brief', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ partner: 'Missing fields' }),
  });
  assert.equal(response.status, 422);
  assert.match(body.error, /required/);
});
