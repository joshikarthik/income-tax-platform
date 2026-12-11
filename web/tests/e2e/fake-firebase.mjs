// A stand-in for Google's Firebase library, used ONLY by the click-through test, so the test
// needs no internet and no emulators. It keeps everything in memory.
// The page loads this file once per Firebase URL, so the shared state hangs off `window`.
const shared = (window.__fake ??= { store: new Map(), uploads: new Map(), users: new Map(),
  listeners: [], current: null });
const { store, uploads, users, listeners } = shared;
const notify = () => listeners.forEach((cb) => cb(shared.current));
const lastPart = (path) => path.split('/').pop();
const parentOf = (path) => path.split('/').slice(0, -1).join('/');

export const initializeApp = (config) => ({ config });
export const getAuth = () => ({});
export const connectAuthEmulator = () => {};
export const getFirestore = () => ({});
export const connectFirestoreEmulator = () => {};
export const getStorage = () => ({});
export const connectStorageEmulator = () => {};

export function onAuthStateChanged(_auth, callback) {
  listeners.push(callback);
  queueMicrotask(() => callback(shared.current));
  return () => {};
}
export async function createUserWithEmailAndPassword(_auth, email, password) {
  if (users.has(email)) throw Object.assign(new Error('exists'), { code: 'auth/email-already-in-use' });
  if (password.length < 6) throw Object.assign(new Error('weak'), { code: 'auth/weak-password' });
  const user = { uid: `uid-${users.size + 1}`, email };
  users.set(email, { user, password });
  shared.current = user; notify();
  return { user };
}
export async function signInWithEmailAndPassword(_auth, email, password) {
  const found = users.get(email);
  if (!found || found.password !== password) {
    throw Object.assign(new Error('bad'), { code: 'auth/invalid-credential' });
  }
  shared.current = found.user; notify();
  return { user: found.user };
}
export async function signOut() { shared.current = null; notify(); }

export const doc = (_db, path) => ({ path, id: lastPart(path) });
export const collection = (_db, path) => ({ path });
export async function setDoc(ref, data) { store.set(ref.path, { ...data }); }
export async function updateDoc(ref, data) { store.set(ref.path, { ...store.get(ref.path), ...data }); }
export async function getDocs(col) {
  const docs = [...store.entries()].filter(([p]) => parentOf(p) === col.path).map(([path, data]) => ({
    id: lastPart(path), data: () => ({ ...data }), ref: { path, id: lastPart(path) } }));
  return { docs, forEach: (fn) => docs.forEach(fn) };
}
export function writeBatch() {
  const ops = [];
  return {
    delete: (ref) => ops.push(() => store.delete(ref.path)),
    set: (ref, data) => ops.push(() => store.set(ref.path, { ...data })),
    commit: async () => ops.forEach((op) => op()),
  };
}
export const ref = (_storage, path) => ({ path });
export async function uploadBytes(reference, bytes, meta) {
  uploads.set(reference.path, { size: bytes.byteLength, type: meta.contentType });
}