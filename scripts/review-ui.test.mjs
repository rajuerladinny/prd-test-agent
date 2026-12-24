import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {setTimeout as delay} from 'node:timers/promises';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';

test('upload, draft, review, edit and download a framework-specific plan', {timeout:60000}, async t => {
  const server = spawn('python', ['-m','uvicorn','backend.app:app','--port','4173'], {env:{...process.env,OPENAI_API_KEY:''}});
  t.after(async()=>{if(server.exitCode===null){server.kill();await once(server,'exit');}});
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
  await page.getByRole('heading',{name:'Prove that every requirement was tested'}).waitFor();
  await page.getByRole('button',{name:'Design tests',exact:true}).click();
  await page.getByLabel('Upload Markdown PRD').setInputFiles('examples/feature.md');
  await page.getByRole('button',{name:'Draft plan'}).click();
  await page.getByText('Add the actions and checks this scenario needs.',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Order cancellation'}).click();
  await page.getByText('Check that status says Cancelled',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Edit steps'}).click();
  await page.getByLabel('Expected text for step 4',{exact:true}).waitFor();
  const box = page.getByRole('checkbox').first();
  await box.check();
  const target = page.getByLabel('Target for step 2',{exact:true});
  await target.fill('updated-cancel');
  assert.equal(await box.isChecked(),false);
  await target.fill('cancel');
  await page.getByRole('button',{name:'Add step',exact:false}).click();
  await page.getByLabel('Action for step 5',{exact:true}).selectOption('reload');
  await box.click();
  assert.equal(await box.isChecked(),false);
  await page.getByLabel('Action for step 5',{exact:true}).selectOption('fill');
  await page.getByLabel('Target for step 5',{exact:true}).fill('postcode');
  await page.getByLabel('Value to type for step 5',{exact:true}).fill('AB10 1AA');
  await page.getByLabel('Action for step 5',{exact:true}).selectOption('check');
  assert.equal(await page.getByLabel('Value to type for step 5',{exact:true}).count(),0);
  await page.getByRole('button',{name:'Remove step 5',exact:true}).click();
  await page.getByRole('button',{name:'Move step 2 down',exact:true}).click();
  assert.equal(await page.getByLabel('Action for step 2',{exact:true}).inputValue(),'reload');
  await page.getByRole('button',{name:'Move step 3 up',exact:true}).click();
  assert.equal(await page.getByLabel('Target for step 2',{exact:true}).inputValue(),'cancel');
  await page.getByRole('button',{name:'Advanced JSON',exact:true}).click();
  const steps=page.getByLabel('Test steps',{exact:true});
  const source=await steps.inputValue();
  assert.equal(JSON.parse(source).length,4);
  await steps.fill('[]');
  await box.click();
  assert.equal(await box.isChecked(),false);
  await steps.fill(source);
  await page.getByRole('button',{name:'Visual editor',exact:true}).click();
  await box.check();
  await page.getByLabel('Review status',{exact:true}).selectOption('approved');
  assert.equal(await page.locator('.scenario-list li').count(),1);
  await page.getByLabel('Review status',{exact:true}).selectOption('all');
  await page.getByLabel('Search scenarios',{exact:true}).fill('dispatched');
  assert.equal(await page.locator('.scenario-list li').count(),1);
  await page.getByLabel('Search scenarios',{exact:true}).fill('');
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  await page.setViewportSize({width:1440,height:1000});
  await page.getByLabel('Test framework').selectOption('selenium');
  const downloaded = page.waitForEvent('download');
  await page.getByRole('button',{name:'Download reviewed plan'}).click();
  const plan = JSON.parse(await readFile(await (await downloaded).path(),'utf8'));
  assert.equal(plan.framework,'selenium');
  assert.deepEqual(plan.requirements.map(r => r.approved),[true,false]);
});

test('public demo shows recorded bugs, then a sample review, export and tour', {timeout:60000}, async t=>{
  const server=spawn('python',['-m','uvicorn','backend.app:app','--port','4173'],{env:{...process.env,PUBLIC_DEMO:'true',PRIVATE_DEMO_AUTH:'false',OPENAI_API_KEY:''}});
  t.after(async()=>{if(server.exitCode===null){server.kill();await once(server,'exit');}});
  const deadline=Date.now()+15000;
  while(true){
    if(server.exitCode!==null||Date.now()>deadline) throw Error('Public demo failed to start.');
    try{if((await fetch('http://127.0.0.1:4173/health')).ok)break;}catch{}
    await delay(100);
  }
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined});
  t.after(()=>browser.close());
  const page=await browser.newPage();
  await page.goto('http://127.0.0.1:4173');
  // The replay plays by itself and can be paused. With reduced motion it goes straight to the result.
  await page.getByRole('button',{name:'Pause',exact:true}).click();
  await page.getByRole('button',{name:'Play',exact:true}).click();
  await page.getByText('Release stopped',{exact:true}).waitFor();
  await page.emulateMedia({reducedMotion:'reduce'});
  const report=page.getByLabel('Recorded test report');
  await report.getByText('10 of 11 requirements passed.').waitFor();
  await page.getByText('Nothing is broken',{exact:true}).click();
  await report.getByText('11 of 11 requirements passed.').waitFor();
  await page.getByText('Refreshing the page loses the quote',{exact:true}).click();
  await report.getByText('The price was gone after a refresh.').waitFor();
  await report.getByText('See the evidence').click();
  await page.waitForFunction(()=>{const img=document.querySelector('.finding img');return img?.complete&&img.naturalWidth>0;});
  assert.equal(await page.getByRole('button',{name:'Saved workspace',exact:true}).count(),0);
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));

  await page.getByRole('button',{name:'Try it with a sample PRD'}).click();
  await page.getByText('Check that error says Enter your postcode',{exact:true}).waitFor();
  const approval=page.getByRole('checkbox');
  await approval.check();
  await page.getByRole('button',{name:'Review the next one'}).click();
  await page.getByText('Type 12345 into postcode',{exact:true}).waitFor();
  assert.equal(await approval.isChecked(),false);
  await page.getByRole('button',{name:'Download 1 test file (.zip)'}).waitFor();
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  await page.getByRole('button',{name:'Take the tour',exact:true}).click();
  await page.locator('.tour-tip').waitFor();
  await page.getByRole('button',{name:'Skip',exact:true}).click();
  assert.equal((await page.request.get('http://127.0.0.1:4173/api/workspace/runs')).status(),404);
});
