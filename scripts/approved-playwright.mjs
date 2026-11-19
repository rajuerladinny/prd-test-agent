import { execFileSync } from 'node:child_process';
import { readFile, mkdir, mkdtemp, writeFile, appendFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import http from 'node:http';
import { chromium } from 'playwright';
import { generate } from './adapters.mjs';
import { pathToFileURL } from 'node:url';

const contract = JSON.parse(await readFile(process.argv[2], 'utf8'));
const scenario = contract.scenario;
const sha = execFileSync('git', ['rev-parse', 'HEAD'], {encoding:'utf8'}).trim();
if (scenario.revision !== sha || process.env.GITHUB_SHA !== sha ||
    process.env.GITHUB_REPOSITORY?.toLowerCase() !== scenario.repository ||
    scenario.framework !== 'playwright' || !/^prd-results-[a-f0-9-]{36}-playwright-[a-f0-9]{64}$/.test(contract.artifact_prefix)) {
  throw Error('Checkout does not match approved contract');
}
const html = execFileSync('git', ['show', sha + ':' + scenario.preview_file], {maxBuffer:2*1024*1024});
const server = http.createServer((req,res) => {
  if (req.url !== '/') { res.writeHead(404).end(); return; }
  res.setHeader('Content-Type','text/html; charset=utf-8');
  res.end(html);
});
await new Promise((ok,fail) => server.once('error',fail).listen(0,'127.0.0.1',ok));
let browser;
try {
  const baseURL = 'http://127.0.0.1:' + server.address().port;
  await mkdir('results',{recursive:true});
  const dir = await mkdtemp('results/approved-');
  const spec = resolve(dir,'approved.spec.ts');
  const assertions = [{test_id: scenario.test_id, expected_text: scenario.expected_text},
    ...(scenario.additional_assertions ?? [])];
  if (assertions.length < 1 || assertions.length > 10 ||
      assertions.some(a => typeof a.test_id !== 'string' || !/^[a-zA-Z0-9_-]{1,100}$/.test(a.test_id) ||
        typeof a.expected_text !== 'string' || !a.expected_text.trim() ||
        a.expected_text.trim() !== a.expected_text || a.expected_text.length > 1000)) {
    throw Error('Invalid approved assertion contract');
  }
  const steps = [['open','/']];
  const interactions = scenario.interactions ?? [];
  if (!Array.isArray(interactions) || interactions.length > 16) throw Error('Invalid approved interaction sequence');
  for (const step of interactions) {
    if (step.action === 'reload' && Object.keys(step).length === 1) steps.push(['reload']);
    else if (step.action === 'click' && Object.keys(step).length === 2 &&
             /^[a-zA-Z0-9_-]{1,100}$/.test(step.test_id)) steps.push(['click',step.test_id]);
    else if (step.action === 'text' && Object.keys(step).length === 3 &&
             /^[a-zA-Z0-9_-]{1,100}$/.test(step.test_id) &&
             typeof step.expected_text === 'string' && step.expected_text.trim() === step.expected_text &&
             step.expected_text.length > 0 && step.expected_text.length <= 1000)
      steps.push(['text',step.test_id,step.expected_text]);
    else throw Error('Invalid approved interaction');
  }
  steps.push(...assertions.map(a => ['text',a.test_id,a.expected_text]));
  await writeFile(spec, generate('playwright',scenario.scenario_id,steps));
  let status = 'blocked';
  try {
    browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH || undefined});
    const page = await browser.newPage({baseURL, serviceWorkers:'block'});
    await page.context().route('**/*',route => new URL(route.request().url()).origin === baseURL ? route.continue() : route.abort());
    page.setDefaultTimeout(5000);
    const generated = await import(pathToFileURL(spec));
    try { await generated.run(page); status = 'passed'; }
    catch (error) { status = 'failed'; console.error(error.message); }
  } catch (error) { console.error(error.message); }
  // A fresh directory prevents mixing old and new reports on a reused runner.
  await mkdir('approved-evidence');
  await writeFile('approved-evidence/results.json', JSON.stringify({results:[
    {scenario_id:scenario.scenario_id, requirement_id:scenario.requirement_id, status}
  ]}));
  await appendFile(process.env.GITHUB_OUTPUT,'name=' + contract.artifact_prefix + '-a' + process.env.GITHUB_RUN_ATTEMPT + '\n');
  console.log(scenario.scenario_id, status);
  if (status !== 'passed') process.exitCode = 1;
} finally {
  await browser?.close();
  server.close();
}
