// Helpers used by the web app (phase 6) to prepare a document record before upload.
// They run in the browser and in Node, because they only use the standard Web Crypto API.

export const DOCUMENT_KINDS = [
  'salary_slip',
  'form16',
  'form26as_ais',
  'interest_certificate',
  'investment_proof',
  'health_premium_receipt',
  'capital_gains_statement',
];

export const MAX_FILE_BYTES = 10 * 1024 * 1024;
export const ALLOWED_TYPES = ['application/pdf', 'image/png', 'image/jpeg'];

/** SHA-256 of the file's bytes as 64 lowercase hex characters. */
export async function sha256Hex(bytes) {
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
}

/** Build the Firestore record for a file, or throw an Error that explains what is wrong. */
export async function buildDocumentRecord({ uid, docId, kind, fy, fileName, contentType, bytes }) {
  if (!DOCUMENT_KINDS.includes(kind)) throw new Error(`unknown document kind: ${kind}`);
  if (!ALLOWED_TYPES.includes(contentType)) throw new Error(`file type not allowed: ${contentType}`);
  if (bytes.byteLength === 0) throw new Error('the file is empty');
  if (bytes.byteLength > MAX_FILE_BYTES) throw new Error('the file is larger than 10 MB');
  if (!/^[0-9]{4}-[0-9]{2}$/.test(fy)) throw new Error('financial year must look like 2025-26');
  return {
    kind,
    fy,
    fileName,
    sizeBytes: bytes.byteLength,
    sha256: await sha256Hex(bytes),
    storagePath: `users/${uid}/documents/${docId}/${fileName}`,
    status: 'pending',
  };
}