// Re-record the runs shown on the Overview page: node scripts/record-sample-report.mjs
import {copyFile, mkdir, readFile, rm, writeFile} from 'node:fs/promises';
import {chromium} from 'playwright';
import {bugs, plant} from './quote-bugs.mjs';
import {runQuotePlan} from './quote-run.mjs';

const page = await readFile('demo/quote.html', 'utf8');
const images = 'review/public/sample';
await rm(images, {recursive: true, force: true});
await mkdir(images, {recursive: true});
const runs = [];
const plan = JSON.parse(await readFile('examples/home-insurance-plan.json', 'utf8')).requirements;
const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined});

// What the page itself displayed once the followed test pressed its button, for the replay.
async function shown(html, id) {
  const view = await browser.newPage();
  await view.route('**/*', route => route.fulfill({contentType: 'text/html; charset=utf-8', body: html}));
  const act = {
    open: path => view.goto('http://demo.local' + path), click: id => view.getByTestId(id).click(),
    fill: (id, value) => view.getByTestId(id).fill(value), check: id => view.getByTestId(id).check(),
    select: (id, label) => view.getByTestId(id).selectOption({label}),
  };
  for (const [action, ...values] of plan[Number(id.slice(3)) - 1].steps) if (act[action]) await act[action](...values);
  const text = {};
  for (const id of ['error', 'outcome', 'price']) if (await view.getByTestId(id).isVisible()) text[id] = await view.getByTestId(id).textContent();
  await view.close();
  return text;
}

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
  const follow = bug ? bug.breaks[0] : 'AC-3';
  runs.push({title: bug ? bug.title : 'Nothing is broken', follow, shown: await shown(bug ? plant(page, bug) : page, follow), results});
}
await browser.close();
await writeFile('examples/sample-report.json', JSON.stringify({
  note: 'Recorded Playwright runs of examples/home-insurance-plan.json. Regenerate with scripts/record-sample-report.mjs.', runs}, null, 2) + '\n');
console.log(runs.map(run => run.title + ': ' + run.results.filter(r => r.status !== 'Passed').map(r => r.id + ' ' + r.status + ' ' + r.detail)).join('\n'));
