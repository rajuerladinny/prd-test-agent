// Re-record the runs shown on the Overview page: node scripts/record-sample-report.mjs
import {copyFile, mkdir, readFile, rm, writeFile} from 'node:fs/promises';
import {bugs, plant} from './quote-bugs.mjs';
import {runQuotePlan} from './quote-run.mjs';

const page = await readFile('demo/quote.html', 'utf8');
const images = 'review/public/sample';
await rm(images, {recursive: true, force: true});
await mkdir(images, {recursive: true});
const runs = [];
for (const bug of [null, ...bugs]) {
  const {folder, rows} = await runQuotePlan(bug ? plant(page, bug) : page);
  const results = [];
  for (const {id, requirement, status, detail, screenshot} of rows) {
    const row = {id, requirement, status};
    if (status !== 'Passed') {
      // Colour codes and call logs help in a terminal, not on a page.
      row.detail = detail.replace(/\u001b\[[0-9;]*m/g, '').split('\nCall log:')[0].trim();
      if (bug) row.found = bug.found;
      if (screenshot) {
        const name = id + '.png';
        await copyFile(folder + '/' + screenshot, images + '/' + name);
        row.screenshot = '/sample/' + name;
      }
    }
    results.push(row);
  }
  runs.push({title: bug ? bug.title : 'Nothing is broken', results});
}
await writeFile('examples/sample-report.json', JSON.stringify({
  note: 'Recorded Playwright runs of examples/home-insurance-plan.json. Regenerate with scripts/record-sample-report.mjs.', runs}, null, 2) + '\n');
console.log(runs.map(run => run.title + ': ' + run.results.filter(r => r.status !== 'Passed').map(r => r.id + ' ' + r.status + ' ' + r.detail)).join('\n'));
