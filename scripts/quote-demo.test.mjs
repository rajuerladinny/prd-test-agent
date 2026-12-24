// Proof for the home insurance example: the reviewed plan passes on the sample page,
// and each planted bug fails exactly the requirements it breaks.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {bugs, plant, requirementCount} from './quote-bugs.mjs';
import {runQuotePlan} from './quote-run.mjs';

const page = await readFile('demo/quote.html', 'utf8');

test('the reviewed plan passes on the working page', async () => {
  const {code, rows} = await runQuotePlan(page);
  assert.deepEqual(rows.map(r => [r.id, r.status, r.detail]),
    Array.from({length: requirementCount}, (_, i) => ['AC-' + (i + 1), 'Passed', undefined]));
  assert.equal(code, 0);
});
for (const bug of bugs) {
  test('caught: ' + bug.title, async () => {
    const {code, rows} = await runQuotePlan(plant(page, bug));
    assert.deepEqual(rows.filter(r => r.status !== 'Passed').map(r => [r.id, r.status]), bug.breaks.map(id => [id, 'Failed']));
    assert.equal(code, 1);
  });
}
