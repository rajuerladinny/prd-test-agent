// Draft command checks in a real browser. The AI reply is made up, so these prove the
// plumbing, not how well a real model drafts. Use npm run measure:draft for that.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {execFile} from 'node:child_process';
import http from 'node:http';
import {once} from 'node:events';
import {mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {draftPlan} from './draft.mjs';
import {measure} from './measure-draft.mjs';
import {readPage} from './page.mjs';

const node = (args, env = {}) => new Promise(done => execFile(process.execPath, args, {env: {...process.env, ANTHROPIC_API_KEY: '', OPENAI_API_KEY: '', TARGET_URL: '', ...env}},
  (error, stdout, stderr) => done({code: error?.code ?? 0, stdout, stderr})));
async function folder(t) {
  const path = await mkdtemp(join(tmpdir(), 'draft-test-'));
  t.after(() => rm(path, {recursive: true, force: true}));
  return path;
}

test('read fields, options and what starts hidden, but not scripts or typed values', async t => {
  const file = join(await folder(t), 'my form.html');
  await writeFile(file, `<title>Form</title><body><label>Name <input data-testid="name" value="Private Person"></label>
    <label>Size <select data-testid="size"><option>Small</option><option disabled>Large</option></select></label>
    <button>Plain</button><p data-testid="later" hidden>Unseen message</p><x-box></x-box>
    <script>const secret='SCRIPT-ONLY';const root=document.querySelector('x-box').attachShadow({mode:'open'});
    root.innerHTML='<button data-testid="inner">Inside</button>';</script>`);
  const page = await readPage(file);
  assert.equal(page.path, '/my%20form.html');
  assert.deepEqual(page.elements.map(e => [e.testId, e.visible]), [['name', true], ['size', true], ['later', false], ['inner', true]]);
  assert.deepEqual([page.elements[0].label, page.elements[1].label, page.elements[1].options], ['Name', 'Size', ['Small']]);
  assert.deepEqual(page.withoutTestId.map(e => e.text), ['Plain']);
  assert.doesNotMatch(JSON.stringify(page), /Private Person|SCRIPT-ONLY|Unseen message/);
});

test('read a URL, and stop on errors, sign-in redirects and pages without test IDs', async t => {
  const other = http.createServer((_, res) => res.end('<p data-testid="login">Sign in</p>')).listen(0, '127.0.0.1');
  await once(other, 'listening');
  const server = http.createServer((req, res) => {
    if (req.url === '/away') return res.writeHead(302, {location: 'http://127.0.0.1:' + other.address().port}).end();
    if (req.url === '/moved') return res.writeHead(302, {location: '/form?step=1'}).end();
    res.writeHead(req.url === '/broken' ? 500 : 200, {'content-type': 'text/html'});
    res.end(req.url === '/bare' ? '<p>Hi</p>' : '<p data-testid="hello">Hi</p>');
  }).listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => { for (const s of [other, server]) { s.closeAllConnections(); s.close(); } });
  const base = 'http://127.0.0.1:' + server.address().port;
  const moved = await readPage(base + '/moved');
  assert.deepEqual([moved.requestedPath, moved.path], ['/moved', '/form?step=1']);
  await assert.rejects(readPage(base + '/away'), /sign-in page/);
  await assert.rejects(readPage(base + '/broken'), /HTTP 500/);
  await assert.rejects(readPage(base + '/bare'), /No data-testid/);
  await assert.rejects(readPage('http://user:pass@127.0.0.1/'), /user name and password/);
});

test('the command needs no key for a dry run and never replaces a plan', async t => {
  const out = join(await folder(t), 'plan.json');
  const args = ['scripts/draft.mjs', 'examples/home-insurance.md', 'demo/quote.html', '--out', out];
  const dry = await node([...args, '--dry-run']);
  assert.equal(dry.code, 0);
  assert.match(dry.stdout, /"testId": "postcode"/);
  assert.doesNotMatch(dry.stdout, /Enter your postcode|sessionStorage/);
  const missing = await node(args);
  assert.deepEqual([missing.code, /Set ANTHROPIC_API_KEY/.test(missing.stderr)], [1, true]);
  await writeFile(out, 'approved work');
  const kept = await node(args, {ANTHROPIC_API_KEY: 'made-up'});
  assert.match(kept.stderr, /already exists/);
  assert.equal(await readFile(out, 'utf8'), 'approved work');
});

test('an HTML file plan runs with --page, only after approval, and never on another page', async t => {
  const dir = await folder(t);
  const [file, prd, plan] = ['app.html', 'prd.md', 'plan.json'].map(name => join(dir, name));
  await writeFile(file, '<p data-testid="hello">Hi</p>');
  await writeFile(prd, '## Acceptance criteria\n- The page says Hi.');
  const row = {text: 'The page says Hi.', approved: false, note: 'A note', steps: [['open', '/app.html'], ['text', 'hello', 'Hi']]};
  const run = async approved => {
    await writeFile(plan, JSON.stringify({requirements: [{...row, approved}]}));
    return node(['scripts/run.mjs', prd, plan, '--page', file]);
  };
  assert.match((await run(false)).stdout, /AC-1 Needs review/);
  const passed = await run(true);
  assert.match(passed.stdout, /AC-1 Passed/);
  assert.match(await readFile(passed.stdout.match(/results\/run-\w+/)[0] + '/report.md', 'utf8'), /Note: A note/);
  assert.match((await node(['scripts/run.mjs', prd, plan], {})).stdout, /AC-1 Failed/);
  assert.match((await node(['scripts/run.mjs', prd, plan, '--page', file], {TARGET_URL: 'http://127.0.0.1:1'})).stderr, /not both/);
});

test('the demo measurement counts passes, failures and empty drafts separately', async () => {
  const prd = await readFile('examples/home-insurance.md', 'utf8');
  const quote = [['open', '/quote.html'], ['fill', 'postcode', 'ZZ1 1ZZ'], ['select', 'bedrooms', '3'], ['fill', 'rebuild-cost', '200000'],
    ['check', 'confirm'], ['click', 'get-quote']];
  const made = {'AC-3': [...quote, ['text', 'price', '£186.00']], 'AC-4': [...quote, ['text', 'price', '£246.00']]};
  const requirements = await draftPlan({prd, page: await readPage('demo/quote.html'), askAI: async ({user}) => ({drafts: JSON.parse(user).requirements.map(({id}) =>
    made[id] ? {id, covers: 'full', steps: made[id], reason: ''} : {id, covers: 'none', steps: [], reason: 'Made-up reply.'})})});
  const plan = {requirements};
  const report = await measure(plan);
  assert.deepEqual([report.total, report.passed, report.empty], [11, 1, 9]);
  assert.deepEqual(report.rows.filter(row => row.result !== 'Left empty').map(row => [row.id, row.result]), [['AC-3', 'Passed'], ['AC-4', 'Failed']]);
  assert.equal(report.bugs.filter(bug => bug.caught).length, 0);
  assert.ok(requirements.every(row => row.approved === false));
});
