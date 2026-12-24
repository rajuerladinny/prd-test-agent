// Measures drafting on the bundled insurance demo, and only there.
// This is the one place where drafted tests run without a person's approval: it approves a
// temporary copy, and the PRD and page are fixed. The saved plan stays unapproved.
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {parseArgs} from 'node:util';
import {draft, options} from './draft.mjs';
import {bugs, plant} from './quote-bugs.mjs';
import {runQuotePlan} from './quote-run.mjs';

const PRD = 'examples/home-insurance.md';
const PAGE = 'demo/quote.html';

/** Run drafted demo tests unedited, on the working page and on each planted bug. */
export async function measure(plan) {
  const html = await readFile(PAGE, 'utf8');
  const folder = await mkdtemp(join(tmpdir(), 'prd-measure-'));
  try {
    const copy = join(folder, 'plan.json');
    await writeFile(copy, JSON.stringify({...plan, requirements: plan.requirements.map(row => ({...row, approved: row.steps.length > 0}))}));
    const working = await runQuotePlan(html, copy);
    const rows = working.rows.map((row, i) => ({id: row.id, requirement: row.requirement, note: plan.requirements[i].note,
      result: plan.requirements[i].steps.length ? row.status : 'Left empty', detail: row.detail}));
    const caught = [];
    const waiting = [...bugs.entries()];
    // Each run has its own server and browser. Two at a time keeps slow computers from causing timeouts.
    await Promise.all([1, 2].map(async () => {
      for (let next = waiting.shift(); next; next = waiting.shift()) {
        const [index, bug] = next;
        const {rows: broken} = await runQuotePlan(plant(html, bug), copy);
        const failed = broken.filter((row, i) => row.status === 'Failed' && rows[i].result === 'Passed').map(row => row.id);
        caught[index] = {title: bug.title, expected: bug.breaks, failed, caught: bug.breaks.every(id => failed.includes(id))};
      }
    }));
    return {total: rows.length, passed: rows.filter(row => row.result === 'Passed').length,
      partial: rows.filter(row => row.result === 'Passed' && row.note?.startsWith('Covers only part')).length,
      empty: rows.filter(row => row.result === 'Left empty').length, rows, bugs: caught};
  } finally {
    await rm(folder, {recursive: true, force: true});
  }
}

async function main() {
  const {values} = parseArgs({options});
  const {plan, spent} = await draft({prd: await readFile(PRD, 'utf8'), source: PAGE, provider: values.provider,
    model: values.model, price: values.price, maxCost: Number(values['max-cost'])});
  await mkdir('results', {recursive: true});
  const out = await mkdtemp('results/draft-');
  await writeFile(out + '/plan.json', JSON.stringify(plan, null, 2) + '\n');  // saved first, because it has been paid for
  const report = {draftedBy: plan.draftedBy, cost: spent, ...await measure(plan)};
  await writeFile(out + '/measurement.json', JSON.stringify(report, null, 2) + '\n');
  for (const row of report.rows) console.log(row.id + '  ' + row.result + '  ' + row.requirement + (row.note ? '\n      ' + row.note : ''));
  console.log('\n' + report.passed + ' of ' + report.total + ' drafted tests pass without editing. ' + report.partial + ' of those check only part of the requirement. ' + report.empty + ' were left empty.');
  console.log(report.bugs.filter(bug => bug.caught).length + ' of ' + report.bugs.length + ' planted bugs are caught:');
  for (const bug of report.bugs) console.log('  ' + (bug.caught ? 'caught  ' : 'missed  ') + bug.title);
  console.log('\nModel: ' + report.draftedBy + '. Cost: about $' + spent.toFixed(4) + '. Saved in ' + out + '.');
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  await main().catch(error => { console.error(error.message); process.exitCode = 1; });
}
