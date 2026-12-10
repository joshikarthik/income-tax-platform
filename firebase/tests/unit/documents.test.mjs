import assert from 'node:assert/strict';
import { test } from 'node:test';

import { buildDocumentRecord, sha256Hex } from '../../src/documents.mjs';

const text = (s) => new TextEncoder().encode(s);

test('sha256 of "abc" matches the published test vector', async () => {
  assert.equal(
    await sha256Hex(text('abc')),
    'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
  );
});

test('sha256 of an empty input matches the published test vector', async () => {
  assert.equal(
    await sha256Hex(new Uint8Array()),
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
  );
});

test('a record has the fields the database rules require, with status pending', async () => {
  const record = await buildDocumentRecord({
    uid: 'alice',
    docId: 'd1',
    kind: 'form16',
    fy: '2025-26',
    fileName: 'form16.pdf',
    contentType: 'application/pdf',
    bytes: text('abc'),
  });
  assert.deepEqual(Object.keys(record).sort(), [
    'fileName', 'fy', 'kind', 'sha256', 'sizeBytes', 'status', 'storagePath',
  ]);
  assert.equal(record.status, 'pending');
  assert.equal(record.sizeBytes, 3);
  assert.equal(record.storagePath, 'users/alice/documents/d1/form16.pdf');
});

test('bad input is refused with a clear message', async () => {
  const base = {
    uid: 'alice', docId: 'd1', kind: 'form16', fy: '2025-26',
    fileName: 'a.pdf', contentType: 'application/pdf', bytes: text('x'),
  };
  await assert.rejects(buildDocumentRecord({ ...base, kind: 'selfie' }), /unknown document kind/);
  await assert.rejects(buildDocumentRecord({ ...base, contentType: 'text/html' }), /not allowed/);
  await assert.rejects(buildDocumentRecord({ ...base, bytes: new Uint8Array() }), /empty/);
  await assert.rejects(buildDocumentRecord({ ...base, fy: '2025' }), /financial year/);
  await assert.rejects(
    buildDocumentRecord({ ...base, bytes: new Uint8Array(10 * 1024 * 1024 + 1) }),
    /10 MB/,
  );
});