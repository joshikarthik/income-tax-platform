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