import assert from 'node:assert/strict';
import { createServer, request } from 'node:http';
import { afterEach, test } from 'node:test';
import express from 'express';
import { createScreeningProxyRouter } from './screening-proxy';

const realFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = realFetch;
});

test('screening proxy forwards requests and preserves upstream response status', async () => {
  let upstreamUrl = '';
  let upstreamBody = '';
  globalThis.fetch = (async (url: string | URL | Request, init?: RequestInit) => {
    upstreamUrl = String(url);
    upstreamBody = String(init?.body);
    return new Response('{"result":"screened"}', {
      status: 201,
      headers: { 'Content-Type': 'application/json' },
    });
  }) as typeof fetch;

  const app = express();
  app.use(express.json());
  app.use(createScreeningProxyRouter('http://127.0.0.1:8001'));
  const server = createServer(app);
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));

  try {
    const address = server.address();
    assert.ok(address && typeof address !== 'string');
    const response = await new Promise<{
      status: number | undefined;
      body: string;
      contentType: string | undefined;
    }>((resolve, reject) => {
      const req = request(
        {
          hostname: '127.0.0.1',
          port: address.port,
          path: '/api/geo/screen',
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
        },
        (res) => {
          const chunks: Buffer[] = [];
          res.on('data', (chunk: Buffer) => chunks.push(chunk));
          res.on('end', () =>
            resolve({
              status: res.statusCode,
              body: Buffer.concat(chunks).toString('utf8'),
              contentType: res.headers['content-type'],
            }),
          );
        },
      );
      req.on('error', reject);
      req.end('{"geometry":{"type":"Polygon"}}');
    });

    assert.equal(upstreamUrl, 'http://127.0.0.1:8001/api/geo/screen');
    assert.equal(upstreamBody, '{"geometry":{"type":"Polygon"}}');
    assert.equal(response.status, 201);
    assert.equal(response.body, '{"result":"screened"}');
    assert.match(response.contentType ?? '', /application\/json/);
  } finally {
    await new Promise<void>((resolve, reject) =>
      server.close((error) => (error ? reject(error) : resolve())),
    );
  }
});
