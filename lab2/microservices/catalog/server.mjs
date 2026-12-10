import { createServer } from 'node:http';
import { pathToFileURL } from 'node:url';
import { json, serve } from '../shared/http.mjs';

const products = Object.freeze([
  Object.freeze({ id: 'p1', name: 'DevOps notebook', priceCents: 5000 }),
  Object.freeze({ id: 'p2', name: 'Cloud sticker', priceCents: 1500 }),
]);

export function createCatalogServer() {
  return createServer((request, response) => {
    const path = new URL(request.url, 'http://localhost').pathname;
    if (request.method !== 'GET') return json(response, 405, { error: 'Method not allowed' });
    if (path === '/health' || path === '/ready') return json(response, 200, { status: 'ok' });
    if (path === '/products') return json(response, 200, products);
    const match = /^\/products\/(p[0-9]+)$/.exec(path);
    const product = match && products.find((item) => item.id === match[1]);
    return product ? json(response, 200, product) : json(response, 404, { error: 'Not found' });
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) serve(createCatalogServer());
