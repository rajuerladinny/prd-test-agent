import {test} from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdtempSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {buildFiles, crc32, renderSpec, slug, zip} from './specs.mjs';

const steps = [['open', '/orders/42'], ['click', 'cancel-order'], ['reload'],
  ['text', 'order-status', 'Cancelled'], ['hidden', 'cancel-order']];
const rows = [
  {text: 'After cancelling a pending order, the status reads Cancelled even after refreshing.', steps, approved: true},
  {text: 'Not approved yet', steps, approved: false},
];

test('each framework gets a standard test file with the approved steps', () => {
  const pw = renderSpec('playwright', rows[0].text, steps, 0);
  assert.equal(pw.name, 'ac-01-after-cancelling-a-pending-order-the-status-reads.spec.ts');
  assert.match(pw.content, /import \{ test, expect \} from '@playwright\/test';/);
  assert.match(pw.content, /await page\.goto\("\/orders\/42"\);/);
  assert.match(pw.content, /toHaveText\("Cancelled"\)/);
  assert.match(pw.content, /toBeHidden\(\)/);
  const cy = renderSpec('cypress', rows[0].text, steps, 0);
  assert.ok(cy.name.endsWith('.cy.ts'));
  assert.match(cy.content, /cy\.reload\(\);/);
  const se = renderSpec('selenium', rows[0].text, steps, 0);
  assert.ok(se.name.endsWith('.selenium.test.mjs'));
  assert.match(se.content, /from 'selenium-webdriver'/);
});

test('generated JavaScript files are valid syntax', () => {
  const dir = mkdtempSync(join(tmpdir(), 'specs-'));
  const file = join(dir, 'check.mjs');
  writeFileSync(file, renderSpec('selenium', rows[0].text, steps, 0).content);
  execFileSync(process.execPath, ['--check', file]);
});

test('form steps are written for each framework and values stay data', () => {
  const value = '`${process.exit(1)}`"); //';
  const form = [['open', '/'], ['fill', 'postcode', value], ['select', 'excess', '£250'], ['check', 'confirm'], ['text', 'price', '£186.00']];
  const pw = renderSpec('playwright', 'Quote', form, 0).content;
  assert.ok(pw.includes('getByTestId("postcode").fill(' + JSON.stringify(value) + ')'));
  assert.ok(pw.includes('selectOption({ label: "£250" })'));
  assert.ok(pw.includes('getByTestId("confirm").check()'));
  const cy = renderSpec('cypress', 'Quote', form, 0).content;
  assert.ok(cy.includes('.clear().type(' + JSON.stringify(value) + ', { parseSpecialCharSequences: false })'));
  assert.ok(cy.includes('.select("£250")') && cy.includes('.check()'));
  const file = join(mkdtempSync(join(tmpdir(), 'form-')), 'check.mjs');
  writeFileSync(file, renderSpec('selenium', 'Quote', form, 0).content);
  execFileSync(process.execPath, ['--check', file]);
  assert.throws(() => renderSpec('playwright', 'x', [['open', '/'], ['fill', 'postcode']], 0), /Add a value/);
});

test('PRD text cannot become code', () => {
  const hostile = 'x"); process.exit(1); //\n*/ evil()';
  const out = renderSpec('playwright', hostile, [['open', '/'], ['text', 'status', hostile]], 0).content;
  assert.ok(out.includes(JSON.stringify(hostile)));
  for (const line of out.split('\n')) {
    // The text only appears in a one-line comment or inside an escaped string literal.
    if (line.includes('evil')) assert.ok(line.startsWith('// Requirement') || line.includes('\\n*/ evil()'), line);
  }
  const dir = mkdtempSync(join(tmpdir(), 'hostile-'));
  const file = join(dir, 'hostile.mjs');
  writeFileSync(file, renderSpec('selenium', hostile, [['open', '/'], ['text', 'status', hostile]], 0).content);
  execFileSync(process.execPath, ['--check', file]);  // still one valid program, nothing injected
  assert.throws(() => renderSpec('playwright', 'x', [['open', 'https://evil.example']], 0), /same-site/);
  assert.throws(() => renderSpec('playwright', 'x', [['open', '/'], ['click', 'a"] , b']], 0), /data-testid/);
  assert.throws(() => renderSpec('puppeteer', 'x', steps, 0), /Unsupported/);
});

test('only approved rows become files, in the repository folder, with a README', () => {
  const files = buildFiles('playwright', rows, 'e2e/prd-test-agent', 'acme/shop');
  assert.deepEqual(files.map(f => f.path), [
    'e2e/prd-test-agent/ac-01-after-cancelling-a-pending-order-the-status-reads.spec.ts',
    'e2e/prd-test-agent/README.md']);
  assert.match(files[1].content, /for `acme\/shop`/);
  assert.deepEqual(buildFiles('playwright', [rows[1]]), []);
  assert.throws(() => buildFiles('playwright', rows, '../outside'), /Invalid folder/);
});

test('slugs are short and stable', () => {
  assert.equal(slug('Hello, World!', 2), 'ac-03-hello-world');
  assert.equal(slug('***', 0), 'ac-01');
});

test('zip output opens with a standard tool', () => {
  assert.equal(crc32(new TextEncoder().encode('123456789')), 0xcbf43926);
  const files = buildFiles('cypress', rows, 'cypress/e2e/prd-test-agent');
  const dir = mkdtempSync(join(tmpdir(), 'zip-'));
  const archive = join(dir, 'tests.zip');
  writeFileSync(archive, zip(files));
  const listing = execFileSync('python3', ['-c',
    'import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); assert z.testzip() is None; print("\\n".join(z.namelist())); print(z.read(z.namelist()[0]).decode()[:30])',
    archive], {encoding: 'utf8'});
  assert.match(listing, /cypress\/e2e\/prd-test-agent\/README\.md/);
  assert.match(listing, /\/\/ Generated by PRD Test Agent/);
});
