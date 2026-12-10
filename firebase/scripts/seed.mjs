// Load the synthetic taxpayers into the LOCAL emulators (never into a live project).
// Start the emulators first (npm run emulators), then run: npm run seed
import { readFileSync } from 'node:fs';

process.env.FIRESTORE_EMULATOR_HOST ??= '127.0.0.1:8080';
process.env.FIREBASE_AUTH_EMULATOR_HOST ??= '127.0.0.1:9099';

const { initializeApp } = await import('firebase-admin/app');
const { getAuth } = await import('firebase-admin/auth');
const { getFirestore } = await import('firebase-admin/firestore');

initializeApp({ projectId: 'demo-income-tax' });
const auth = getAuth();
const db = getFirestore();

const people = JSON.parse(readFileSync('../data/synthetic/taxpayers.json', 'utf8'));

for (const person of people) {
  const uid = person.id;
  try {
    await auth.createUser({ uid, email: `${uid}@example.test`, password: 'demo-password-1' });
  } catch (error) {
    if (error.code !== 'auth/uid-already-exists') throw error;
  }
  await db.doc(`users/${uid}`).set(person.profile);
  await db.doc(`users/${uid}/years/${person.year.fy}`).set({
    assessmentYear: person.year.assessmentYear,
    status: person.year.status,
  });
  let index = 1;
  for (const entry of person.entries) {
    await db.doc(`users/${uid}/years/${person.year.fy}/entries/e${index++}`).set(entry);
  }
  for (const doc of person.documents) {
    const { id, ...record } = doc;
    await db.doc(`users/${uid}/documents/${id}`).set({
      ...record,
      storagePath: `users/${uid}/documents/${id}/${record.fileName}`,
    });
  }
  console.log(`seeded ${uid}`);
}