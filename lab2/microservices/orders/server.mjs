import { createServer } from 'node:http';
import { randomUUID } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { json, readJson, serve } from '../shared/http.mjs';

export function createOrdersServer({ catalogUrl = process.env.CATALOG_URL || 'http://catalog:8080', fetchProduct = fetch } = {}) {
  return createServer(async (request, response) => {
    const path = new URL(request.url, 'http://localhost').pathname;
    if (request.method === 'GET' && (path === '/health' || path === '/ready')) {
      return json(response, 200, { status: 'ok' });
    }
    if (path !== '/orders') return json(response, 404, { error: 'Not found' });
    if (request.method !== 'POST') return json(response, 405, { error: 'Method not allowed' });
    try {
      const input = await readJson(request);
      if (!input || typeof input.productId !== 'string' || !/^p[0-9]+$/.test(input.productId) || !Number.isInteger(input.quantity) || input.quantity < 1 || input.quantity > 100) {
        return json(response, 400, { error: 'productId and integer quantity 1..100 are required' });
      }
      // Product ID is constrained above; clients cannot select an arbitrary URL.
      const upstream = await fetchProduct(`${catalogUrl}/products/${input.productId}`, { signal: AbortSignal.timeout(3000) });
      if (upstream.status === 404) return json(response, 404, { error: 'Product not found' });
      if (!upstream.ok) return json(response, 502, { error: 'Catalog unavailable' });
      const product = await upstream.json();
      if (!Number.isSafeInteger(product.priceCents) || product.priceCents < 0) return json(response, 502, { error: 'Invalid catalog response' });
      const totalCents = product.priceCents * input.quantity;
      if (!Number.isSafeInteger(totalCents)) return json(response, 502, { error: 'Invalid catalog response' });
      // No persistence is needed for this CI/CD lab: return a stateless quotation.
      return json(response, 201, { id: randomUUID(), productId: input.productId, quantity: input.quantity, totalCents });
    } catch (error) {
      return json(response, error.status || 502, { error: error.status ? error.message : 'Catalog unavailable' });
    }
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) serve(createOrdersServer());
