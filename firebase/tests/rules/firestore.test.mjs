import { after, before, beforeEach, describe, test } from 'node:test';

import { assertFails, assertSucceeds } from '@firebase/rules-unit-testing';

import { document, entry, profile, startEnvironment } from './helpers.mjs';

let env;

before(async () => {
  env = await startEnvironment();
});

beforeEach(async () => {
  await env.clearFirestore();
});

after(async () => {
  await env.cleanup();
});

const alice = () => env.authenticatedContext('alice').firestore();
const bob = () => env.authenticatedContext('bob').firestore();
const nobody = () => env.unauthenticatedContext().firestore();

describe('who can see what', () => {
  test('a person can write and read their own profile', async () => {
    await assertSucceeds(alice().doc('users/alice').set(profile));
    await assertSucceeds(alice().doc('users/alice').get());
  });

  test('a person cannot read or write someone else\'s profile', async () => {
    await env.withSecurityRulesDisabled(async (ctx) => {
      await ctx.firestore().doc('users/alice').set(profile);
    });
    await assertFails(bob().doc('users/alice').get());
    await assertFails(bob().doc('users/alice').set(profile));
  });

  test('a signed-out visitor can do nothing', async () => {
    await env.withSecurityRulesDisabled(async (ctx) => {
      await ctx.firestore().doc('users/alice').set(profile);
    });
    await assertFails(nobody().doc('users/alice').get());
    await assertFails(nobody().doc('users/alice').set(profile));
  });

  test('another person cannot read or add entries or documents under my account', async () => {
    await env.withSecurityRulesDisabled(async (ctx) => {
      await ctx.firestore().doc('users/alice/years/2025-26/entries/e1').set(entry);
      await ctx.firestore().doc('users/alice/documents/d1').set(document);
    });
    await assertFails(bob().doc('users/alice/years/2025-26/entries/e1').get());
    await assertFails(bob().doc('users/alice/years/2025-26/entries/e2').set(entry));
    await assertFails(bob().doc('users/alice/documents/d1').get());
    await assertFails(bob().doc('users/alice/documents/d2').set(document));
  });

  test('collections the app does not use are closed to everyone', async () => {
    await assertFails(alice().doc('secrets/anything').set({ a: 1 }));
    await assertFails(alice().doc('users/alice/other/x').set({ a: 1 }));
  });
});

describe('what a valid record looks like', () => {
  test('an entry with whole paise is accepted', async () => {
    await assertSucceeds(alice().doc('users/alice/years/2025-26/entries/e1').set(entry));
  });

  test('an entry with fractional, negative or text money is refused', async () => {
    const path = 'users/alice/years/2025-26/entries/e1';
    await assertFails(alice().doc(path).set({ ...entry, amountPaise: 100.5 }));
    await assertFails(alice().doc(path).set({ ...entry, amountPaise: -1 }));
    await assertFails(alice().doc(path).set({ ...entry, amountPaise: '1500000' }));
  });

  test('an entry with an unknown kind or an extra field is refused', async () => {
    const path = 'users/alice/years/2025-26/entries/e1';
    await assertFails(alice().doc(path).set({ ...entry, kind: 'lottery' }));
    await assertFails(alice().doc(path).set({ ...entry, note: 'sneaky' }));
  });

  test('a year must be named like 2025-26', async () => {
    const year = { assessmentYear: '2026-27', status: 'draft' };
    await assertSucceeds(alice().doc('users/alice/years/2025-26').set(year));
    await assertFails(alice().doc('users/alice/years/last-year').set(year));
  });

  test('a document record needs a real sha256 and starts as pending', async () => {
    const path = 'users/alice/documents/d1';
    await assertSucceeds(alice().doc(path).set(document));
    await assertFails(alice().doc('users/alice/documents/d2').set({ ...document, sha256: 'abc' }));
    await assertFails(
      alice().doc('users/alice/documents/d3').set({ ...document, status: 'verified' }),
    );
    await assertFails(
      alice().doc('users/alice/documents/d4').set({ ...document, sizeBytes: 99999999 }),
    );
  });
});

describe('document status can only move forward, and only to "uploaded"', () => {
  beforeEach(async () => {
    await env.withSecurityRulesDisabled(async (ctx) => {
      await ctx.firestore().doc('users/alice/documents/d1').set(document);
    });
  });

  test('pending to uploaded is allowed', async () => {
    await assertSucceeds(alice().doc('users/alice/documents/d1').update({ status: 'uploaded' }));
  });

  test('a person cannot mark their own document verified', async () => {
    await assertFails(alice().doc('users/alice/documents/d1').update({ status: 'verified' }));
  });

  test('the recorded hash cannot be changed afterwards', async () => {
    const other = '0'.repeat(64);
    await assertFails(alice().doc('users/alice/documents/d1').update({ sha256: other }));
  });
});