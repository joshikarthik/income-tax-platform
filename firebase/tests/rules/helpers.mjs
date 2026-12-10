import { readFileSync } from 'node:fs';
import { initializeTestEnvironment } from '@firebase/rules-unit-testing';

export const PROJECT_ID = 'demo-income-tax';

export async function startEnvironment() {
  return initializeTestEnvironment({
    projectId: PROJECT_ID,
    firestore: { rules: readFileSync('firestore.rules', 'utf8') },
    storage: { rules: readFileSync('storage.rules', 'utf8') },
  });
}

export const profile = { displayName: 'Demo Taxpayer', residency: 'resident', ageBand: 'below_60' };

export const entry = { kind: 'salary', amountPaise: 150000000, label: 'Gross salary' };

export const document = {
  kind: 'form16',
  fy: '2025-26',
  fileName: 'form16.pdf',
  sizeBytes: 3,
  sha256: 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
  storagePath: 'users/alice/documents/d1/form16.pdf',
  status: 'pending',
};