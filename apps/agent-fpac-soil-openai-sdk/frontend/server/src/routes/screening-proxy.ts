import { Router } from 'express';

export function createScreeningProxyRouter(
  screeningApiBaseUrl?: string,
): ReturnType<typeof Router> {
  const router = Router();
  if (!screeningApiBaseUrl) return router;

  const endpoint = new URL(
    '/api/geo/screen',
    screeningApiBaseUrl.endsWith('/')
      ? screeningApiBaseUrl
      : `${screeningApiBaseUrl}/`,
  );

  router.post('/api/geo/screen', async (req, res) => {
    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'content-type': req.get('content-type') ?? 'application/json',
        },
        body: JSON.stringify(req.body),
      });
      const body = Buffer.from(await response.arrayBuffer());
      const contentType = response.headers.get('content-type');

      res.status(response.status);
      if (contentType) res.setHeader('content-type', contentType);
      res.send(body);
    } catch (error) {
      console.error(
        '[/api/geo/screen proxy] Upstream request failed:',
        error instanceof Error ? error.name : 'UnknownError',
      );
      res.status(502).json({ error: 'screening_unavailable' });
    }
  });

  return router;
}
