import assert from 'node:assert/strict';
import { setTimeout } from 'node:timers/promises';
import { mkdir, writeFile } from 'node:fs/promises';

const base = process.env.APP_URL || 'http://127.0.0.1:18080';
let lastError;
for (let attempt = 0; attempt < 30; attempt++) {
  try {
    const health = await fetch(`${base}/health`, { signal: AbortSignal.timeout(3000) });
    assert.equal(health.status, 200);
    const response = await fetch(`${base}/orders`, {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ productId: 'p1', quantity: 2 }), signal: AbortSignal.timeout(5000),
    });
    assert.equal(response.status, 201);
    const body = await response.json();
    assert.equal(body.totalCents, 10000);
    const evidence = { timestamp: new Date().toISOString(), url: base, status: 'PASS', healthStatus: health.status, orderStatus: response.status, order: body };
    await mkdir('reports', { recursive: true });
    await writeFile(process.env.SMOKE_REPORT || 'reports/docker-smoke.json', JSON.stringify(evidence, null, 2) + '\n');
    console.log(JSON.stringify(evidence, null, 2));
    process.exit(0);
  } catch (error) {
    lastError = error;
    await setTimeout(1000);
  }
}
throw new Error('Microservices smoke test did not pass', { cause: lastError });
