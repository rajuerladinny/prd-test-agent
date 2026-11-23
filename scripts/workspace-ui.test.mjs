import {test} from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync,spawn} from 'node:child_process';
import {readFile,writeFile} from 'node:fs/promises';
import {setTimeout as delay} from 'node:timers/promises';
import {chromium} from 'playwright';

test('private saved workflow persists reviewed scenarios and verified evidence', {timeout:120000}, async t=>{
  const revision = execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
  const metadata = process.env.WORKSPACE_MODE === 'verify'
    ? JSON.parse(await readFile('workspace-evidence.json','utf8')) : undefined;
  const server = spawn('python',['-m','scripts.workspace_fixture_server'],{env:{
    ...process.env, WORKSPACE_REVISION:revision, PRIVATE_DEMO_AUTH:'true',ENABLE_ORCHESTRATION:'true',
    DEMO_USERNAME:'ci-reviewer',DEMO_PASSWORD:'ci-workspace-password',REVIEW_ORIGIN:'http://127.0.0.1:4173',
    ORCHESTRATION_API_TOKEN:'ci-owner-service',ORCHESTRATION_RUNNER_READ_TOKEN:'ci-runner-service',
    EVIDENCE_REPOSITORY:process.env.GITHUB_REPOSITORY,EVIDENCE_REVISION_SHA:revision,
    EVIDENCE_WORKFLOW_ID:String(metadata?.workflow_id ?? ''),
    GITHUB_ACTIONS_READ_TOKEN:process.env.GH_TOKEN ?? ''
  }});
  server.stdout.on('data',chunk=>process.stderr.write(chunk));
  server.stderr.on('data',chunk=>process.stderr.write(chunk));
  t.after(()=>server.kill());
  const until=Date.now()+15000;
  while(true){
    if(server.exitCode!==null || Date.now()>until) throw Error('Workspace service failed to start.');
    try{if((await fetch('http://127.0.0.1:4173/health')).ok)break;}catch{}
    await delay(100);
  }
  assert.equal((await fetch('http://127.0.0.1:4173/api/workspace/runs')).status,401);
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || undefined});
  t.after(()=>browser.close());
  const context=await browser.newContext({httpCredentials:{username:'ci-reviewer',password:'ci-workspace-password'}});
  const page=await context.newPage();
  await page.goto('http://127.0.0.1:4173');
  await page.getByRole('button',{name:'Saved workspace',exact:true}).click();
  await page.getByLabel('Repository (owner/name)',{exact:true}).fill(process.env.GITHUB_REPOSITORY);
  await page.getByLabel('Saved run requirements',{exact:true}).fill('## Acceptance criteria\n- A newly opened order displays Pending.');
  const created=page.waitForResponse(r=>r.url().endsWith('/api/orchestration/runs') && r.request().method()==='POST');
  await page.getByRole('button',{name:'Analyze and save run',exact:true}).click();
  const response=await created;
  assert.equal(response.status(),201);
  const run=await response.json();
  try {
    await page.getByRole('heading',{name:'Review requirements',exact:true}).waitFor();
    await page.getByLabel('Decision for REQ-001',{exact:true}).selectOption('approved');
  } catch (error) {
    console.error('Workspace state:', await page.locator('main').innerText());
    throw error;
  }
  await page.getByLabel('Search saved runs',{exact:true}).fill(run.id);
  assert.equal(await page.locator('.run-history li').count(),1);
  await page.getByLabel('Search saved runs',{exact:true}).fill('no-matching-run');
  assert.equal(await page.locator('.run-history li').count(),0);
  await page.getByLabel('Search saved runs',{exact:true}).fill('');
  await page.getByRole('button',{name:'Save requirement review',exact:true}).click();
  await page.getByRole('button',{name:'Approve run and lock requirement review',exact:true}).click();
  const article=page.locator('article').filter({has:page.getByRole('heading',{name:'REQ-001-POSITIVE',exact:true})}).first();
  await article.getByLabel('Git commit SHA',{exact:true}).fill(revision);
  await article.getByLabel('HTML preview file',{exact:true}).fill('demo/index.html');
  await article.getByLabel('Final test ID',{exact:true}).fill('status');
  await article.getByLabel('Expected visible text',{exact:true}).fill('Pending');
  await article.getByRole('button',{name:'Add step',exact:false}).click();
  await article.getByLabel('Action for step 1',{exact:true}).selectOption('text');
  await article.getByLabel('Target for step 1',{exact:true}).fill('status');
  await article.getByLabel('Expected text for step 1',{exact:true}).fill('Pending');
  await article.getByRole('button',{name:'Add step',exact:false}).click();
  await article.getByLabel('Action for step 2',{exact:true}).selectOption('reload');
  await article.getByRole('button',{name:'Approve and save scenario',exact:true}).click();
  await page.getByText('Run this single scenario in GitHub Actions at the approved commit, then enter its run and artifact IDs.',{exact:true}).waitFor();
  const traceDownload=page.waitForEvent('download');
  await page.getByRole('button',{name:'Download traceability',exact:true}).click();
  const trace=JSON.parse(await readFile(await (await traceDownload).path(),'utf8'));
  assert.equal(trace.run_id,run.id);
  assert.equal(trace.rows[0].review,'approved');
  assert.equal(trace.rows[0].approvals.length,1);
  assert.deepEqual(trace.rows[0].receipts,[]);
  const exported=await fetch('http://127.0.0.1:4173/api/orchestration/runs/'+run.id+'/playwright/REQ-001-POSITIVE/approved/'+revision,
    {headers:{Authorization:'Bearer ci-runner-service'}});
  assert.equal(exported.status,200);
  const contract=await exported.json();
  assert.deepEqual(contract.scenario.interactions,[{action:'text',test_id:'status',expected_text:'Pending'},{action:'reload'}]);
  await writeFile('workspace-contract.json',JSON.stringify(contract));
  if(metadata){
    await page.getByLabel('GitHub Actions run ID',{exact:true}).fill(String(metadata.run_id));
    await page.getByLabel('GitHub artifact ID',{exact:true}).fill(String(metadata.artifact_id));
    await page.getByRole('button',{name:'Verify and save report',exact:true}).click();
    await page.getByRole('button',{name:'Download verified report',exact:true}).waitFor();
    assert.match(await page.locator('main').innerText(),/Scenario execution verified/);
    const download=page.waitForEvent('download');
    await page.getByRole('button',{name:'Download verified report',exact:true}).click();
    const report=JSON.parse(await readFile(await (await download).path(),'utf8'));
    assert.equal(report.artifact_contents_verified,true);
    assert.equal(report.generated_test_execution_verified,true);
    assert.equal(report.producer_reported_outcomes.passed,1);
    assert.equal(report.artifact_id,metadata.artifact_id);
    assert.equal(report.verified_coverage_pct,0);
  }else{
    execFileSync(process.execPath,['scripts/approved-playwright.mjs','workspace-contract.json'],{
      stdio:'inherit',env:{...process.env,GITHUB_SHA:revision}
    });
  }
  await page.reload();
  await page.getByRole('button',{name:'Saved workspace',exact:true}).click();
  await page.getByLabel('Run UUID',{exact:true}).fill(run.id);
  await page.getByRole('button',{name:'Load saved run',exact:true}).click();
  await page.getByText('Run this single scenario in GitHub Actions at the approved commit, then enter its run and artifact IDs.',{exact:true}).waitFor();
  if(metadata) await page.getByRole('button',{name:'Download verified report',exact:true}).waitFor();
  const html=await page.content();
  assert.ok(!html.includes('ci-owner-service'));
  assert.ok(!html.includes('ci-runner-service'));
});

