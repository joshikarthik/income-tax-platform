// The app's "conductor": it connects the page (HTML) to the engine, the forms and Firebase.
// Rule of thumb used in this project: other files do the thinking; this file only wires.
import { FIELDS, readForm } from './form.js';
import { paiseToPlain, parseRupees } from './money.js';
import {
  escapeHtml, renderComparison, renderGuide, renderReconciliation, renderSummary, renderTrace,
  renderWhatIf, whatIfSummary, yearLabel,
} from './view.js';
import { startEngineInBrowser } from './engine-browser.js';
import { pickConfig } from './firebase-config.js';

// A tiny shortcut: $('save') finds the page element whose id is "save".
const $ = (id) => document.getElementById(id);

const DEFAULT_YEAR = '2025-26';
const state = {
  engine: null, services: null, user: null, lastRequest: null, lastReply: null,
  year: DEFAULT_YEAR, years: [], lastReconciliation: null,
};

/** The entry for the year currently selected: { year, law, assessmentYear, sources }. */
function currentYear() {
  return state.years.find((y) => y.year === state.year);
}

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
  const reply = state.engine.calculate(request, state.year);
  state.lastRequest = request;
  state.lastReply = reply;
  // Empty the old what-if answer WITHOUT say(): say('') would also set hidden = true,
  // and the next what-if answer would then stay invisible.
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
  const alternative = state.engine.calculate({ ...state.lastRequest, deductions_paise: deductions }, state.year);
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
    const entry = currentYear();
    if (!entry) throw new Error('The tax engine is still loading. Try again in a moment.');
    await state.services.saveYear(
      state.user.uid, { year: entry.year, assessmentYear: entry.assessmentYear ?? entry.year }, request);
    say($('save-message'), 'Saved.');
  }));
  $('load').addEventListener('click', () => guarded($('save-message'), async () => {
    const boxes = await state.services.loadYear(state.user.uid, state.year);
    writeBoxes(boxes);
    showErrors({});
    say($('save-message'), Object.keys(boxes).length ? 'Loaded your saved figures.' : 'Nothing saved yet.');
  }));
  $('vault-form').addEventListener('submit', (e) => {
    e.preventDefault();
    guarded($('vault-message'), async () => {
      const file = $('vault-file').files[0];
      if (!file) throw new Error('Choose a file first.');
      await state.services.uploadDocument(state.user.uid, $('vault-kind').value, file, state.year);
      say($('vault-message'), 'Uploaded. Its fingerprint is recorded.');
      $('vault-file').value = '';
      await refreshDocuments();
    });
  });
}

/* ---------- Choosing the year ---------- */

function showYearNote() {
  const entry = currentYear();
  const firstSource = entry.sources?.[0];
  $('year-note').textContent = yearLabel(entry);
  $('rules-note').textContent = `Rules for ${yearLabel(entry)}` +
    (firstSource ? `, first source read on ${firstSource.date_read}.` : '.') +
    ' Surcharge, and incomes above Rs 50 lakh, are not supported yet.';
}

function setUpYearChoice() {
  state.years = state.engine.years();
  if (!state.years.some((y) => y.year === state.year)) state.year = state.years.at(-1).year;
  const select = $('year');
  select.innerHTML = state.years.map((y) =>
    `<option value="${escapeHtml(y.year)}">${escapeHtml(y.year)}</option>`).join('');
  select.value = state.year;
  select.disabled = false;
  select.addEventListener('change', () => {
    state.year = select.value;
    state.lastReply = null;
    buildQuestions();
    $('summary-result').innerHTML = '';
    $('guide-result').innerHTML = '';
    $('summary-print').hidden = true;
    // A result for another year would be misleading, so clear it.
    $('results').hidden = true;
    $('explain').hidden = true;
    $('whatif-card').hidden = true;
    $('results-empty').hidden = false;
    say($('results-error'), '');
    showYearNote();
  });
  showYearNote();
}

/* ---------- Reconciliation ---------- */

async function onReconcile() {
  const [mine, statement] = [$('recon-mine').files[0], $('recon-statement').files[0]];
  say($('recon-error'), '');
  say($('recon-note'), '');
  $('recon-result').innerHTML = '';
  $('recon-use').hidden = true;
  if (!mine || !statement) {
    say($('recon-error'), 'Choose both files first: your records and the statement.', true);
    return;
  }
  // file.text() reads the file's text inside the browser; nothing is sent anywhere.
  const reply = state.engine.reconcile(await mine.text(), await statement.text());
  if (!reply.ok) {
    say($('recon-error'), reply.error, true);
    return;
  }
  state.lastReconciliation = reply;
  $('recon-result').innerHTML = renderReconciliation(reply);
  $('recon-use').hidden = false;
}

function onUseStatementTotal() {
  const reply = state.lastReconciliation;
  if (!reply) return;
  $('f-tds').value = paiseToPlain(reply.statement_tax_total_paise);
  say($('recon-note'),
    'The TDS box above now holds the statement total. Press Calculate to see the effect.');
  $('f-tds').focus();
}

/* ---------- Return-ready summary ---------- */

// Builds one yes/no pair of radio buttons per question the filing rules ask for the chosen year.
function buildQuestions() {
  const box = $('summary-questions');
  const questions = state.engine.questions(state.year);
  box.innerHTML = '<legend>About your year</legend>' + questions.map((q, i) =>
    `<div class="question" role="group" aria-labelledby="q-${i}">` +
    `<span id="q-${i}">${escapeHtml(q.question)}</span>` +
    `<label><input type="radio" name="q-${escapeHtml(q.key)}" value="yes"> Yes</label>` +
    `<label><input type="radio" name="q-${escapeHtml(q.key)}" value="no"> No</label></div>`).join('');
}

// Only questions that have been answered are sent; the engine treats a missing answer as "not yet".
function readAnswers() {
  const answers = {};
  for (const q of state.engine.questions(state.year)) {
    const chosen = document.querySelector(`input[name="q-${q.key}"]:checked`);
    if (chosen) answers[q.key] = chosen.value === 'yes';
  }
  return answers;
}

function onSummary() {
  say($('summary-error'), '');
  $('summary-result').innerHTML = '';
  $('guide-result').innerHTML = '';
  $('summary-print').hidden = true;
  const { request, errors } = readForm(readBoxes());
  showErrors(errors);
  if (Object.keys(errors).length > 0) {
    say($('summary-error'), 'Fix the figures in the calculator above first.', true);
    return;
  }
  const rec = state.lastReconciliation;
  const note = rec
    ? { matched: rec.matched, flags: rec.flags.length, statement_tax_total_paise: rec.statement_tax_total_paise }
    : null;
  const reply = state.engine.summary(request, state.year, readAnswers(), note);
  if (!reply.ok) {
    say($('summary-error'), reply.error, true);
    return;
  }
  $('summary-result').innerHTML = renderSummary(reply.summary);
  $('guide-result').innerHTML = renderGuide(reply.guide);
  $('summary-print').hidden = false;
}

/* ---------- Start-up ---------- */

async function start() {
  buildForm();
  $('tax-form').addEventListener('submit', onCalculate);
  $('whatif-run').addEventListener('click', onWhatIf);
  $('recon-run').addEventListener('click', onReconcile);
  $('recon-use').addEventListener('click', onUseStatementTotal);
  $('summary-run').addEventListener('click', onSummary);
  $('summary-print').addEventListener('click', () => window.print());

  connectFirebase(); // runs alongside the engine start-up; neither waits for the other

  try {
    state.engine = await startEngineInBrowser();
    say($('engine-status'), 'Tax engine ready.');
    setUpYearChoice();
    $('calculate').disabled = false;
    $('recon-run').disabled = false;
    $('summary-run').disabled = false;
    buildQuestions();
  } catch (error) {
    console.error(error);
    say($('engine-status'),
      'The tax engine could not start. Reload the page; if it keeps failing, run npm run build.', true);
  }
}

start();