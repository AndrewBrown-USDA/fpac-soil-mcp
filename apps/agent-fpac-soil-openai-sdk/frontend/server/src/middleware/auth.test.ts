import assert from 'node:assert/strict';
import test from 'node:test';
import type { NextFunction, Request, Response } from 'express';
import { authMiddleware, localDevSession } from './auth';

test('local development session is available only when enabled on loopback', () => {
  assert.equal(localDevSession(false, '127.0.0.1'), undefined);
  assert.equal(localDevSession(true, '192.0.2.10'), undefined);
  assert.deepEqual(localDevSession(true, '127.0.0.1')?.user, {
    id: 'local-dev-user',
    email: 'local-dev@localhost',
    name: 'Local Development User',
    preferredUsername: 'local-dev',
    type: 'regular',
  });
});

test('UI-only auth creates a loopback session without enabling local model mode', async () => {
  const previousUiAuth = process.env.FPAC_LOCAL_UI_AUTH;
  const previousLocalDev = process.env.FPAC_LOCAL_DEV;
  process.env.FPAC_LOCAL_UI_AUTH = '1';
  process.env.FPAC_LOCAL_DEV = '';

  const req = {
    socket: { remoteAddress: '127.0.0.1' },
    headers: {},
  } as Request;
  let continued = false;
  const next: NextFunction = () => {
    continued = true;
  };

  try {
    await authMiddleware(req, {} as Response, next);
    assert.equal(continued, true);
    assert.equal(req.session?.user.id, 'local-dev-user');
  } finally {
    process.env.FPAC_LOCAL_UI_AUTH = previousUiAuth ?? '';
    process.env.FPAC_LOCAL_DEV = previousLocalDev ?? '';
  }
});
