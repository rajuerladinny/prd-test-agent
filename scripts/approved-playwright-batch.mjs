import { execFileSync } from 'node:child_process';
import { readFile, mkdir, mkdtemp, writeFile, appendFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import http from 'node:http';
import { chromium } from 'playwright';
import { generate } from './adapters.mjs';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';

const contract = JSON.parse(await readFile(process.argv[2], 'utf8'));
const scenarios = contract.scenarios;
if (!Array.isArray(scenarios) || scenarios.length < 1 || scenarios.length > 10 ||
    new Set(scenarios.map(s => s.scenario_id)).size !== scenarios.length) {
  throw Error('Invalid approved scenario batch');
}
// Recompute the server-side evidence binding before running any browser action.
const canonical = value => {
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (value !== null && typeof value === 'object')
    return '{' + Object.keys(value).sort().map(k => JSON.stringify(k) + ':' + canonical(value[k])).join(',') + '}';
  return JSON.stringify(value);
};
const runIds = new Set(scenarios.map(s => s.run_id));
if (runIds.size !== 1 || !/^[a-f0-9-]{36}$/.test(scenarios[0].run_id)) throw Error('Invalid approval run identity');
const digest = createHash('sha256').update(canonical(scenarios)).digest('hex');
if (contract.artifact_prefix !== 'prd-results-' + scenarios[0].run_id + '-playwright-' + digest)
  throw Error('Approved batch evidence digest mismatch');
const sha = execFileSync('git', ['rev-parse', 'HEAD'], {encoding:'utf8'}).trim();
if (process.env.GITHUB_SHA !== sha ||
    scenarios.some(s => s.revision !== sha || s.repository !== process.env.GITHUB_REPOSITORY?.toLowerCase() || s.framework !== 'playwright') ||
    !/^prd-results-[a-f0-9-]{36}-playwright-[a-f0-9]{64}$/.test(contract.artifact_prefix)) {
  throw Error('Checkout does not match approved contract');
}
const htmlFiles = new Map();
for (const scenario of scenarios) {
  const file = scenario.preview_file;
  if (typeof scenario.scenario_id !== 'string' || !/^REQ-[0-9]{3,}-(POSITIVE|NEGATIVE|EDGE_CASE)$/.test(scenario.scenario_id))
    throw Error('Invalid approved scenario identity');
  if (typeof file !== 'string' || !/^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*(\/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*)*\.html$/.test(file))
    throw Error('Invalid approved HTML path');
  if (!htmlFiles.has(file)) htmlFiles.set(file, execFileSync('git', ['show', sha + ':' + file], {maxBuffer:2*1024*1024}));
}
const server = http.createServer((req,res) => {
  const file = decodeURIComponent(req.url.slice(1));
  if (!htmlFiles.has(file)) { res.writeHead(404).end(); return; }
  res.setHeader('Content-Type','text/html; charset=utf-8');
  res.end(htmlFiles.get(file));
});
await new Promise((ok,fail) => server.once('error',fail).listen(0,'127.0.0.1',ok));
let browser;
try {
  const baseURL = 'http://127.0.0.1:' + server.address().port;
  await mkdir('results',{recursive:true});
  const dir = await mkdtemp('results/approved-');

  browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH || undefined});
  const results = [];
  for (const [index, scenario] of scenarios.entries()) {
    const spec = resolve(dir, 'approved-' + index + '.spec.ts');
    const assertions = [{test_id: scenario.test_id, expected_text: scenario.expected_text},
    ...(scenario.additional_assertions ?? [])];
  if (assertions.length < 1 || assertions.length > 10 ||
      assertions.some(a => typeof a.test_id !== 'string' || !/^[a-zA-Z0-9_-]{1,100}$/.test(a.test_id) ||
        typeof a.expected_text !== 'string' || !a.expected_text.trim() ||
        a.expected_text.trim() !== a.expected_text || a.expected_text.length > 1000)) {
    throw Error('Invalid approved assertion contract');
  }
    const steps = [['open','/' + scenario.preview_file]];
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
      const page = await browser.newPage({baseURL, serviceWorkers:'block'});
    await page.context().route('**/*',route => new URL(route.request().url()).origin === baseURL ? route.continue() : route.abort());
    page.setDefaultTimeout(5000);
    const generated = await import(pathToFileURL(spec));
    try { await generated.run(page); status = 'passed'; }
    catch (error) { status = 'failed'; console.error(error.message); }
    finally { await page.close(); }
    } catch (error) { console.error(error.message); }
    results.push({scenario_id:scenario.scenario_id, requirement_id:scenario.requirement_id, status});
  }
  await mkdir('approved-evidence');
  await writeFile('approved-evidence/results.json', JSON.stringify({results}));
  await appendFile(process.env.GITHUB_OUTPUT,'name=' + contract.artifact_prefix + '-a' + process.env.GITHUB_RUN_ATTEMPT + '\n');
  for (const result of results) console.log(result.scenario_id, result.status);
  if (results.some(r => r.status !== 'passed')) process.exitCode = 1;
} finally {
  await browser?.close();
  server.close();
}
