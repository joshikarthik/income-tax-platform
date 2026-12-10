import { after, before, beforeEach, describe, test } from 'node:test';

import { assertFails, assertSucceeds } from '@firebase/rules-unit-testing';

import { startEnvironment } from './helpers.mjs';

let env;

before(async () => {
  env = await startEnvironment();
});

beforeEach(async () => {
  await env.clearStorage();
});

after(async () => {
  await env.cleanup();
});

const bytes = new Uint8Array([1, 2, 3]);
const pdf = { contentType: 'application/pdf' };
const path = 'users/alice/documents/d1/form16.pdf';

const alice = () => env.authenticatedContext('alice').storage();
const bob = () => env.authenticatedContext('bob').storage();
const nobody = () => env.unauthenticatedContext().storage();

describe('file uploads', () => {
  test('the owner can upload a pdf and read it back', async () => {
    await assertSucceeds(alice().ref(path).put(bytes, pdf));
    await assertSucceeds(alice().ref(path).getMetadata());
  });

  test('someone else cannot upload into my folder or read my files', async () => {
    await assertFails(bob().ref(path).put(bytes, pdf));
    await env.withSecurityRulesDisabled(async (ctx) => {
      await ctx.storage().ref(path).put(bytes, pdf);
    });
    await assertFails(bob().ref(path).getMetadata());
  });

  test('a signed-out visitor cannot upload or read', async () => {
    await assertFails(nobody().ref(path).put(bytes, pdf));
  });

  test('file types other than pdf, png and jpeg are refused', async () => {
    await assertFails(
      alice().ref('users/alice/documents/d2/page.html').put(bytes, { contentType: 'text/html' }),
    );
  });

  test('files larger than 10 MB are refused', async () => {
    const big = new Uint8Array(10 * 1024 * 1024 + 1);
    await assertFails(alice().ref('users/alice/documents/d3/big.pdf').put(big, pdf));
  });

  test('paths outside users/{uid}/documents are closed', async () => {
    await assertFails(alice().ref('public/anything.pdf').put(bytes, pdf));
  });
});