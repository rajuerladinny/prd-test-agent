// Proof for the home insurance example: the reviewed plan passes on the sample page,
// and each planted bug fails exactly the requirements it breaks.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {execFile} from 'node:child_process';
import {once} from 'node:events';
import {readFile} from 'node:fs/promises';
import http from 'node:http';

const page = await readFile('demo/quote.html', 'utf8');
const all = Array.from({length: 11}, (_, i) => 'AC-' + (i + 1));
const bugs = [
  ['the postcode format is not checked', "if (!POSTCODE.test(a.postcode)) return 'Enter a valid UK postcode';", '', ['AC-2']],
  ['the excess discount is dropped', 'if (a.excess === 500) pence = pence * 90 / 100;', '', ['AC-5']],
  ['customers with many claims get a price', 'if (a.claims >= 3)', 'if (a.claims > 3)', ['AC-7']],
  ['expensive homes are priced online', 'if (a.rebuild > 1000000)', 'if (a.rebuild > 10000000)', ['AC-8']],
  ['the quote is lost on refresh', "if (quote) sessionStorage.setItem('quote', JSON.stringify(quote));\n  else ", '', ['AC-11']],
];

async function run(t, html) {
  const server = http.createServer((_, res) => { res.setHeader('Content-Type', 'text/html; charset=utf-8'); res.end(html); });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => server.close());
  const env = {...process.env, TARGET_URL: 'http://127.0.0.1:' + server.address().port};
  const output = await new Promise(done => execFile(process.execPath,
    ['scripts/run.mjs', 'examples/home-insurance.md', 'examples/home-insurance-plan.json'], {env},
    (error, stdout, stderr) => done({code: error?.code ?? 0, stdout, stderr})));
  const folder = output.stdout.match(/results\/run-\w+/)?.[0];
  assert.ok(folder, output.stderr);
  return {code: output.code, rows: JSON.parse(await readFile(folder + '/results.json', 'utf8'))};
}

test('the reviewed plan passes on the working page', async t => {
  const {code, rows} = await run(t, page);
  assert.deepEqual(rows.map(r => [r.id, r.status, r.detail]), all.map(id => [id, 'Passed', undefined]));
  assert.equal(code, 0);
});
for (const [name, code, replacement, expected] of bugs) {
  test('caught: ' + name, async t => {
    assert.equal(page.split(code).length, 2, 'The planted bug no longer matches the page.');
    const result = await run(t, page.replace(code, () => replacement));
    assert.deepEqual(result.rows.filter(r => r.status !== 'Passed').map(r => [r.id, r.status]), expected.map(id => [id, 'Failed']));
    assert.equal(result.code, 1);
  });
}
