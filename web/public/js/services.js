// Everything that talks to Firebase lives in this one file, so the rest of the app never
// needs to know Firebase exists. Firebase is loaded from Google's servers (a CDN) when needed.
import { buildDocumentRecord } from './documents.js'; // copied from firebase/src by `npm run build`
import { toEntries, fromEntries } from './form.js';

const SDK = 'https://www.gstatic.com/firebasejs/12.19.0';

export async function createServices(config) {
  const [appMod, authMod, fsMod] = await Promise.all([
    import(`${SDK}/firebase-app.js`),
    import(`${SDK}/firebase-auth.js`),
    import(`${SDK}/firebase-firestore.js`),
  ]);
  const app = appMod.initializeApp(config.firebase);
  const auth = authMod.getAuth(app);
  const db = fsMod.getFirestore(app);
  if (config.useEmulators) {
    authMod.connectAuthEmulator(auth, 'http://127.0.0.1:9099', { disableWarnings: true });
    fsMod.connectFirestoreEmulator(db, '127.0.0.1', 8080);
  }

  let storage = null;
  let storageMod = null;
  if (config.storageEnabled) {
    storageMod = await import(`${SDK}/firebase-storage.js`);
    storage = storageMod.getStorage(app);
    if (config.useEmulators) storageMod.connectStorageEmulator(storage, '127.0.0.1', 9199);
  }

  const yearPath = (uid, year) => `users/${uid}/years/${year}`;

  return {
    storageEnabled: Boolean(storage),

    /** Calls `callback(user | null)` now and whenever someone signs in or out. */
    onUserChange(callback) {
      return authMod.onAuthStateChanged(auth, (u) =>
        callback(u ? { uid: u.uid, email: u.email } : null));
    },
    async signUp(email, password) {
      const { user } = await authMod.createUserWithEmailAndPassword(auth, email, password);
      // The rules require exactly these three fields on a profile.
      await fsMod.setDoc(fsMod.doc(db, `users/${user.uid}`), {
        displayName: (email.split('@')[0] || 'Taxpayer').slice(0, 80),
        residency: 'resident',
        ageBand: 'below_60',
      });
    },
    signIn: (email, password) => authMod.signInWithEmailAndPassword(auth, email, password),
    signOut: () => authMod.signOut(auth),

    /**
     * Replace the saved figures for one year with `request`.
     * `assessmentYear` is stored in the field the Phase 5 rules call assessmentYear. The 2025 Act has
     * no assessment year, so for those years the caller passes the tax year there (see ADR 0010).
     */
    async saveYear(uid, { year, assessmentYear }, request) {
      await fsMod.setDoc(fsMod.doc(db, yearPath(uid, year)), {
        assessmentYear, status: 'draft' });
      const entriesPath = `${yearPath(uid, year)}/entries`;
      const existing = await fsMod.getDocs(fsMod.collection(db, entriesPath));
      const batch = fsMod.writeBatch(db);
      existing.forEach((d) => batch.delete(d.ref));
      for (const { id, ...entry } of toEntries(request)) {
        batch.set(fsMod.doc(db, `${entriesPath}/${id}`), entry);
      }
      await batch.commit();
    },
    /** The saved figures as text for the form boxes. */
    async loadYear(uid, year) {
      const snap = await fsMod.getDocs(fsMod.collection(db, `${yearPath(uid, year)}/entries`));
      return fromEntries(snap.docs.map((d) => d.data()));
    },

    async listDocuments(uid) {
      const snap = await fsMod.getDocs(fsMod.collection(db, `users/${uid}/documents`));
      return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
    },
    /** Record, upload, then mark as uploaded. The three steps match the Firestore rules. */
    async uploadDocument(uid, kind, file, year) {
      if (!storage) throw new Error('Document storage is switched off for this project.');
      const bytes = await file.arrayBuffer();
      const docId = crypto.randomUUID();
      const record = await buildDocumentRecord({
        uid, docId, kind, fy: year, fileName: file.name, contentType: file.type, bytes });
      const recordRef = fsMod.doc(db, `users/${uid}/documents/${docId}`);
      await fsMod.setDoc(recordRef, record);
      await storageMod.uploadBytes(storageMod.ref(storage, record.storagePath), bytes,
        { contentType: file.type });
      await fsMod.updateDoc(recordRef, { status: 'uploaded' });
      return { id: docId, ...record, status: 'uploaded' };
    },
  };
}