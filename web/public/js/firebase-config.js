// Where the app finds Firebase.
// On your own computer (localhost) it talks to the local emulators with a made-up project.
// For the live site, paste your own project's values below (Firebase console, Project settings).
export const EMULATOR = {
  useEmulators: true,
  storageEnabled: true,
  firebase: { apiKey: 'demo-key', authDomain: 'demo-income-tax.firebaseapp.com',
    projectId: 'demo-income-tax', storageBucket: 'demo-income-tax.appspot.com' },
};

export const LIVE = {
  useEmulators: false,
  storageEnabled: false, // Cloud Storage needs the Blaze plan; keep false on the free Spark plan.
  firebase: { apiKey: 'PASTE-FROM-CONSOLEAIzaSyDD-7hNrni2IO4DTBVX8SvhtTxqa-1rDQw', authDomain: 'taxcompass-demo.firebaseapp.com', projectId: 'taxcompass-demo',
    storageBucket: 'taxcompass-demo.firebasestorage.app', messagingSenderId: "836496155739", appId: '1:836496155739:web:bafbad339fe0dda1534b7e' },
};

export function pickConfig(hostname) {
  return hostname === 'localhost' || hostname === '127.0.0.1' ? EMULATOR : LIVE;
}