// Click-through test in a real Chromium browser. Run: npm run test:e2e   (after npm run build)
const { chromium } = require('playwright');
const { readFileSync } = require('node:fs');
const assert = require('node:assert/strict');

(async () => {
  const { startServer } = await import('../../scripts/serve.mjs');
  const server = await startServer(5199);
  const fake = readFileSync(__dirname + '/fake-firebase.mjs', 'utf8');
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const problems = [];
  page.on('pageerror', (e) => problems.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') problems.push('console: ' + m.text()); });
  await page.route('https://www.gstatic.com/firebasejs/**', (route) =>
    route.fulfill({ contentType: 'text/javascript', body: fake }));

  await page.goto('http://localhost:5199/');
  await page.waitForSelector('#calculate:not([disabled])', { timeout: 120000 });
  assert.match(await page.textContent('#engine-status'), /ready/);

    // 0. the year choice lists both Acts; the 2025 Act has no assessment year
  assert.deepEqual(await page.$$eval('#year option', (o) => o.map((x) => x.value)), ['2025-26', '2026-27']);
  assert.match(await page.textContent('#year-note'), /assessment year 2026-27.*1961/);
  await page.selectOption('#year', '2026-27');
  assert.equal((await page.textContent('#year-note')).trim(), 'Tax Year 2026-27, Income-tax Act, 2025');
  await page.fill('#f-salary', '15,00,000');
  await page.click('#calculate');
  await page.waitForSelector('#results:not([hidden])');
  await page.selectOption('#year', '2025-26'); // changing the year clears the old result
  assert.ok(await page.isHidden('#results'));
  assert.ok(await page.isVisible('#results-empty'));

  // 1. empty state, then a plain calculation
  assert.ok(await page.isVisible('#results-empty'));
  await page.fill('#f-salary', '15,00,000');
  await page.click('#calculate');
  await page.waitForSelector('#results:not([hidden])');
  const verdict = await page.textContent('.verdict');
  assert.match(verdict, /New regime is cheaper/);
  assert.match(await page.textContent('#results'), /₹/);
  await page.click('#explain-new summary');
  assert.match(await page.textContent('#explain-new .trace'), /Standard deduction|Salary income/);

  // 2. validation: plain-words error, focus moves, nothing is calculated
  await page.fill('#f-salary', 'ten lakh');
  await page.click('#calculate');
  assert.match(await page.textContent('#e-salary'), /digits/);
  assert.equal(await page.getAttribute('#f-salary', 'aria-invalid'), 'true');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'f-salary');

  // 3. what-if
  await page.fill('#f-salary', '15,00,000');
  await page.click('#calculate');
  await page.waitForSelector('#whatif-card:not([hidden])');
  await page.fill('#whatif-80c', '1,50,000');
  await page.click('#whatif-run');
  assert.ok(await page.isVisible('#whatif-result'), 'the what-if answer must be visible');
  assert.match(await page.textContent('#whatif-result'), /Old regime: you pay .* less/);
  assert.match(await page.textContent('#whatif-result'), /New regime: no change/);

  // 4. an engine refusal is shown as a message, not a crash
  await page.fill('#f-salary', '9,00,00,000');
  await page.click('#calculate');
  assert.ok(await page.isVisible('#results-error'));

  // 5. account, save, load
  await page.fill('#f-salary', '15,00,000');
  await page.fill('#f-d80c', '1,50,000');
  await page.fill('#auth-email', 'demo@example.test');
  await page.fill('#auth-password', 'demo-password-1');
  await page.click('#sign-up');
  await page.waitForSelector('#auth-signed-in:not([hidden])');
  await page.click('#save');
  await page.waitForFunction(() => document.getElementById('save-message').textContent === 'Saved.');
  await page.fill('#f-salary', '');
  await page.fill('#f-d80c', '');
  await page.click('#load');
  await page.waitForFunction(() => document.getElementById('f-salary').value === '1500000');
  assert.equal(await page.inputValue('#f-d80c'), '150000');

  // 6. vault: upload a tiny pdf
  await page.setInputFiles('#vault-file', { name: 'form16.pdf', mimeType: 'application/pdf',
    buffer: Buffer.from('%PDF-1.4 demo') });
  await page.selectOption('#vault-kind', 'form16');
  await page.click('#vault-upload');
  await page.waitForFunction(() => document.getElementById('vault-list').textContent.includes('form16.pdf'));
  const listText = await page.textContent('#vault-list');
  assert.match(listText, /status uploaded/);
  assert.match(listText, /[0-9a-f]{12}…/);
  const saved = await page.evaluate(() => [...window.__fake.store.keys()]);
  assert.ok(saved.includes('users/uid-1/years/2025-26/entries/salary'), saved.join());

    // 6b. reconciliation: choose two files, see one flag of each kind, use the statement total
  const recon = __dirname + '/../../../data/synthetic/reconciliation/';
  await page.click('#recon-run');
  assert.ok(await page.isVisible('#recon-error'), 'asks for both files when none is chosen');
  await page.setInputFiles('#recon-mine', recon + 'records-with-problems.csv');
  await page.setInputFiles('#recon-statement', recon + 'statement-clean.csv');
  await page.click('#recon-run');
  await page.waitForSelector('.flag');
  assert.equal(await page.locator('.flag').count(), 3);
  const flagsText = await page.textContent('#recon-result');
  assert.match(flagsText, /Not in your records/);
  assert.match(flagsText, /Not in the statement/);
  assert.match(flagsText, /Amount differs/);
  await page.click('#recon-use');
  assert.equal(await page.inputValue('#f-tds'), '129200');
  await page.setInputFiles('#recon-mine', { name: 'bad.csv', mimeType: 'text/csv', buffer: Buffer.from('nonsense') });
  await page.click('#recon-run');
  await page.waitForFunction(() => document.getElementById('recon-error').textContent !== '');
  assert.match(await page.textContent('#recon-error'), /^Your records file:/);

  // 6c. return-ready summary: nine blocks, then a guide once every question is answered
  await page.fill('#f-salary', '1500000');
  await page.click('#summary-run');
  await page.waitForSelector('#summary-result .block');
  assert.equal(await page.locator('#summary-result .block').count(), 9);
  assert.match(await page.textContent('#summary-result'), /No form from this tool fits/);
  assert.match(await page.textContent('#guide-result'), /no filing guide yet/);
  for (const name of await page.$$eval('#summary-questions input[value="no"]', (els) => els.map((e) => e.name))) {
    await page.check(`input[name="${name}"][value="no"]`);
  }
  await page.click('#summary-run');
  await page.waitForSelector('#guide-result .guide-step');
  assert.match(await page.textContent('#summary-result'), /Form to use: ITR-/);
  assert.match(await page.textContent('#guide-result'), /not tax advice/i);
  assert.ok(await page.isVisible('#summary-print'));


  // 7. sign-in errors are friendly; sign out hides saved-data controls
  await page.click('#sign-out');
  await page.waitForSelector('#auth-form:not([hidden])');
  await page.fill('#auth-password', 'wrong-password');
  await page.click('#sign-in');
  await page.waitForFunction(() => /do not match/.test(document.getElementById('auth-message').textContent));
  assert.ok(await page.isHidden('#save'));

  // 8. phone width: no sideways scrolling
  await page.setViewportSize({ width: 360, height: 800 });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));

  await page.screenshot({ path: __dirname + '/screenshot.png', fullPage: true });
  await browser.close(); server.close();
  assert.deepEqual(problems, []);
  console.log('click-through OK');
})().catch((e) => { console.error(e); process.exit(1); });