import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {setTimeout as delay} from 'node:timers/promises';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';

test('upload, draft, review, edit and download a framework-specific plan', {timeout:60000}, async t => {
  const server = spawn('python', ['-m','uvicorn','backend.app:app','--port','4173'], {env:{...process.env,OPENAI_API_KEY:''}});
  t.after(() => server.kill());
  const deadline = Date.now() + 15000;
  while (true) {
    if (server.exitCode !== null || Date.now() >= deadline) throw Error('FastAPI failed to start.');
    try { if ((await fetch('http://127.0.0.1:4173/health')).ok) break; } catch {}
    await delay(100);
  }
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH || undefined});
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:4173');
  await page.getByLabel('Upload Markdown PRD').setInputFiles('examples/feature.md');
  await page.getByRole('button',{name:'Draft plan'}).click();
  await page.getByRole('heading',{name:'Review scenarios'}).waitFor();
  assert.equal(await page.getByLabel('Test steps',{exact:true}).first().inputValue(),'[]');
  await page.getByRole('button',{name:'Load demo'}).click();
  await page.waitForFunction(() => document.querySelector('article textarea')?.value.includes('reload'));
  const box = page.getByRole('checkbox').first();
  await box.check();
  const steps = page.getByLabel('Test steps',{exact:true}).first();
  await steps.fill((await steps.inputValue()) + ' ');
  assert.equal(await box.isChecked(),false);
  await box.check();
  await page.getByLabel('Test framework').selectOption('selenium');
  const downloaded = page.waitForEvent('download');
  await page.getByRole('button',{name:'Download reviewed plan'}).click();
  const plan = JSON.parse(await readFile(await (await downloaded).path(),'utf8'));
  assert.equal(plan.framework,'selenium');
  assert.deepEqual(plan.requirements.map(r => r.approved),[true,false]);
});
