import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { once } from 'node:events';
import { createCatalogServer } from '../catalog/server.mjs';
import { createOrdersServer } from '../orders/server.mjs';

let catalog, orders, catalogUrl, ordersUrl;
async function listen(server) {
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  return `http://127.0.0.1:${server.address().port}`;
}
before(async () => {
  catalog = createCatalogServer();
  catalogUrl = await listen(catalog);
  orders = createOrdersServer({ catalogUrl });
  ordersUrl = await listen(orders);
});
after(async () => {
  await Promise.all([catalog, orders].map((s) => new Promise((resolve) => s.close(resolve))));
});
function order(body, base = ordersUrl, contentType = 'application/json') {
  return fetch(`${base}/orders`, { method: 'POST', headers: { 'content-type': contentType }, body: typeof body === 'string' ? body : JSON.stringify(body) });
}
test('catalog lists products and returns prices in integer cents', async () => {
  const response = await fetch(`${catalogUrl}/products`);
  assert.equal(response.status, 200);
  const products = await response.json();
  assert.equal(products.length, 2);
  assert.equal(products[0].priceCents, 5000);
});
test('orders makes a real HTTP call to catalog and calculates total', async () => {
  const response = await order({ productId: 'p1', quantity: 3 });
  assert.equal(response.status, 201);
  const result = await response.json();
  assert.equal(result.totalCents, 15000);
  assert.match(result.id, /^[0-9a-f-]{36}$/);
});
test('unknown product returns 404', async () => {
  assert.equal((await order({ productId: 'p999', quantity: 1 })).status, 404);
});
test('quantity must be an integer in the allowed range', async () => {
  for (const quantity of [0, -1, 101, 1.5, '2']) assert.equal((await order({ productId: 'p1', quantity })).status, 400);
});
test('rejects malformed JSON, null input, non-JSON content and oversized bodies', async () => {
  assert.equal((await order('{')).status, 400);
  assert.equal((await order('null')).status, 400);
  assert.equal((await order('text', ordersUrl, 'text/plain')).status, 415);
  assert.equal((await order(JSON.stringify({ data: 'x'.repeat(17000) }))).status, 413);
});
test('product input cannot inject a URL or path into the upstream request', async () => {
  for (const productId of ['http://example.com', '../health', 'p1?x=1', '<script>', ['p1']]) assert.equal((await order({ productId, quantity: 1 })).status, 400);
});
test('both services expose health/readiness and reject unsupported routes/methods', async () => {
  for (const base of [catalogUrl, ordersUrl]) {
    for (const path of ['/health', '/ready']) assert.equal((await fetch(`${base}${path}`)).status, 200);
    assert.equal((await fetch(`${base}/missing`)).status, 404);
  }
  assert.equal((await fetch(`${catalogUrl}/products`, { method: 'POST' })).status, 405);
  assert.equal((await fetch(`${ordersUrl}/orders`)).status, 405);
});
test('catalog failure, network failure and invalid pricing fail closed', async () => {
  for (const fetchProduct of [async () => new Response('', { status: 503 }), async () => { throw new Error('internal detail'); }, async () => Response.json({ priceCents: 'bad' }), async () => Response.json({ priceCents: Number.MAX_SAFE_INTEGER })]) {
    const server = createOrdersServer({ fetchProduct });
    const base = await listen(server);
    try {
      const response = await order({ productId: 'p1', quantity: 2 }, base);
      assert.equal(response.status, 502);
      assert.doesNotMatch(await response.text(), /internal detail/);
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  }
});
