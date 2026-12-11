// The app's "conductor": it connects the page (HTML) to the engine, the forms and Firebase.
// Rule of thumb used in this project: other files do the thinking; this file only wires.
import { FIELDS, readForm } from './form.js';
import { parseRupees } from './money.js';
import { escapeHtml, renderComparison, renderTrace, renderWhatIf, whatIfSummary } from './view.js';
import { startEngineInBrowser } from './engine-browser.js';
import { pickConfig } from './firebase-config.js';

// A tiny shortcut: $('save') finds the page element whose id is "save".
const $ = (id) => document.getElementById(id);

const state = { engine: null, services: null, user: null, lastRequest: null, lastReply: null };

/* ---------- Small helpers for showing messages ---------- */

function say(element, text, isProblem = false) {
  element.textContent = text;           // textContent is safe: it can never create HTML
  element.hidden = text === '';
  element.classList.toggle('problem', isProblem);
}

/* ---------- The form ---------- */

function buildForm() {
  const groups = [...new Set(FIELDS.map((f) => f.group))];
  $('fields').innerHTML = groups.map((group) => {
    const boxes = FIELDS.filter((f) => f.group === group).map((f) => `
      <div class="field">
        <label for="f-${f.id}">${escapeHtml(f.label)}</label>
        <p class="help" id="h-${f.id}">${escapeHtml(f.help)}</p>
        <input id="f-${f.id}" name="${f.id}" type="text" inputmode="decimal" autocomplete="off"
               aria-describedby="h-${f.id} e-${f.id}">
        <p class="error" id="e-${f.id}" role="alert"></p>
      </div>`).join('');
    return `<fieldset><legend>${escapeHtml(group)}</legend>${boxes}</fieldset>`;
  }).join('');
  const vaultKinds = $('vault-kind');
  for (const [value, label] of VAULT_KINDS) vaultKinds.add(new Option(label, value));
}

function readBoxes() {
  const raw = {};
  for (const f of FIELDS) raw[f.id] = $(`f-${f.id}`).value;
  return raw;
}

function writeBoxes(values) {
  for (const f of FIELDS) $(`f-${f.id}`).value = values[f.id] ?? '';
}

function showErrors(errors) {
  for (const f of FIELDS) {
    const box = $(`f-${f.id}`);
    const message = errors[f.id] ?? '';
    $(`e-${f.id}`).textContent = message;
    box.setAttribute('aria-invalid', message ? 'true' : 'false');
  }
  const first = FIELDS.find((f) => errors[f.id]);
  if (first) $(`f-${first.id}`).focus(); // move the cursor to the first problem
}

/* ---------- Calculating and showing results ---------- */

function showReply(reply) {
  say($('results-error'), '');
  if (!reply.ok) {
    $('results').hidden = true;
    $('explain').hidden = true;
    $('whatif-card').hidden = true;
    $('results-empty').hidden = true;
    say($('results-error'), reply.error, true);
    return;
  }
  $('results-empty').hidden = true;
  $('results').innerHTML = renderComparison(reply);
  $('results').hidden = false;
  $('explain-new').lastElementChild.innerHTML = renderTrace(reply.new);
  $('explain-old').lastElementChild.innerHTML = renderTrace(reply.old);
  $('explain').hidden = false;
  $('whatif-card').hidden = false;
  $('results-title').focus(); // screen-reader users hear where the answer is
}

function onCalculate(event) {
  event.preventDefault();
  const { request, errors } = readForm(readBoxes());
  showErrors(errors);
  if (Object.keys(errors).length > 0) return;
  const reply = state.engine.calculate(request);
  state.lastRequest = request;
  state.lastReply = reply;
  $('whatif-result').innerHTML = '';
  showReply(reply);
}

function onWhatIf() {
  const parsed = parseRupees($('whatif-80c').value);
  $('whatif-error').textContent = parsed.ok ? '' : parsed.error;
  $('whatif-80c').setAttribute('aria-invalid', parsed.ok ? 'false' : 'true');
  if (!parsed.ok || !state.lastReply?.ok) return;
  const deductions = { ...(state.lastRequest.deductions_paise ?? {}) };
  deductions['80C'] = (deductions['80C'] ?? 0) + parsed.paise;
  const alternative = state.engine.calculate({ ...state.lastRequest, deductions_paise: deductions });
  $('whatif-result').innerHTML = alternative.ok
    ? renderWhatIf(whatIfSummary(state.lastReply, alternative), parsed.paise)
    : `<p class="error">${escapeHtml(alternative.error)}</p>`;
}

/* ---------- Account, saving, documents ---------- */

const VAULT_KINDS = [
  ['salary_slip', 'Salary slip'], ['form16', 'Form 16'], ['form26as_ais', 'Form 26AS or AIS'],
  ['interest_certificate', 'Interest certificate'], ['investment_proof', 'Investment proof (80C)'],
  ['health_premium_receipt', 'Health insurance receipt'],
  ['capital_gains_statement', 'Capital gains statement'],
];

function friendlyFirebaseError(error) {
  const code = error?.code ?? '';
  if (code.includes('invalid-credential') || code.includes('wrong-password') || code.includes('user-not-found')) {
    return 'That email and password do not match an account.';
  }
  if (code.includes('email-already-in-use')) return 'That email already has an account. Try Sign in.';
  if (code.includes('weak-password')) return 'Choose a password with at least 6 characters.';
  if (code.includes('invalid-email')) return 'That email address does not look right.';
  if (code.includes('permission-denied') || code.includes('unauthorized')) {
    return 'The database refused that. Check that the file or figures are valid and that you are signed in.';
  }
  return error?.message || 'Something went wrong. Please try again.';
}

async function refreshDocuments() {
  if (!state.user || !state.services?.storageEnabled) {
    $('vault-list').innerHTML = '';
    return;
  }
  const docs = await state.services.listDocuments(state.user.uid);
  $('vault-list').innerHTML = docs.length === 0
    ? '<li class="muted">No documents yet.</li>'
    : docs.map((d) => `<li>${escapeHtml(d.fileName)} (${escapeHtml(d.kind)}), ` +
        `status ${escapeHtml(d.status)}, fingerprint <code>${escapeHtml(d.sha256.slice(0, 12))}…</code></li>`).join('');
}

function applyUser(user) {
  state.user = user;
  $('auth-form').hidden = Boolean(user);
  $('auth-signed-out').hidden = Boolean(user);
  $('auth-signed-in').hidden = !user;
  $('auth-user').textContent = user?.email ?? '';
  $('save').hidden = !user;
  $('load').hidden = !user;
  $('vault').hidden = !user;
  $('vault-disabled').hidden = !user || state.services?.storageEnabled;
  $('vault-form').hidden = !state.services?.storageEnabled;
  refreshDocuments().catch((e) => say($('vault-message'), friendlyFirebaseError(e), true));
}

async function guarded(messageElement, work) {
  say(messageElement, '');
  try {
    await work();
  } catch (error) {
    say(messageElement, friendlyFirebaseError(error), true);
  }
}

function credentials() {
  return [$('auth-email').value.trim(), $('auth-password').value];
}

async function connectFirebase() {
  try {
    const { createServices } = await import('./services.js');
    state.services = await createServices(pickConfig(location.hostname));
  } catch (error) {
    // The calculator keeps working without Firebase; only accounts are unavailable.
    console.error(error);
    say($('auth-message'), 'Accounts are unavailable right now. The calculator still works.', true);
    $('auth-form').hidden = true;
    return;
  }
  state.services.onUserChange(applyUser);
  $('auth-form').addEventListener('submit', (e) => {
    e.preventDefault();
    guarded($('auth-message'), () => state.services.signIn(...credentials()));
  });
  $('sign-up').addEventListener('click', () =>
    guarded($('auth-message'), () => state.services.signUp(...credentials())));
  $('sign-out').addEventListener('click', () =>
    guarded($('auth-message'), () => state.services.signOut()));
  $('save').addEventListener('click', () => guarded($('save-message'), async () => {
    const { request, errors } = readForm(readBoxes());
    showErrors(errors);
    if (Object.keys(errors).length > 0) return;
    await state.services.saveYear(state.user.uid, request);
    say($('save-message'), 'Saved.');
  }));
  $('load').addEventListener('click', () => guarded($('save-message'), async () => {
    const boxes = await state.services.loadYear(state.user.uid);
    writeBoxes(boxes);
    showErrors({});
    say($('save-message'), Object.keys(boxes).length ? 'Loaded your saved figures.' : 'Nothing saved yet.');
  }));
  $('vault-form').addEventListener('submit', (e) => {
    e.preventDefault();
    guarded($('vault-message'), async () => {
      const file = $('vault-file').files[0];
      if (!file) throw new Error('Choose a file first.');
      await state.services.uploadDocument(state.user.uid, $('vault-kind').value, file);
      say($('vault-message'), 'Uploaded. Its fingerprint is recorded.');
      $('vault-file').value = '';
      await refreshDocuments();
    });
  });
}

/* ---------- Start-up ---------- */

async function start() {
  buildForm();
  $('tax-form').addEventListener('submit', onCalculate);
  $('whatif-run').addEventListener('click', onWhatIf);

  fetch('./rules.json').then((r) => r.json()).then((rules) => {
    const newest = rules.sources?.[0];
    $('rules-note').textContent = `Rules for assessment year ${rules.assessment_year}` +
      (newest ? `, first source read on ${newest.date_read}.` : '.') +
      ' Surcharge, and incomes above Rs 50 lakh, are not supported yet.';
  }).catch(() => {});

  connectFirebase(); // runs alongside the engine start-up; neither waits for the other

  try {
    state.engine = await startEngineInBrowser();
    say($('engine-status'), 'Tax engine ready.');
    $('calculate').disabled = false;
  } catch (error) {
    console.error(error);
    say($('engine-status'),
      'The tax engine could not start. Reload the page; if it keeps failing, run npm run build.', true);
  }
}

start();