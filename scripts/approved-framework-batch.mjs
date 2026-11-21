import { execFileSync } from 'node:child_process';
import { readFile, mkdir, mkdtemp, writeFile, appendFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import http from 'node:http';
import { generate } from './adapters.mjs';

const framework = process.env.APPROVAL_FRAMEWORK;
if (!['cypress','selenium'].includes(framework)) throw Error('Expected Cypress or Selenium framework');
const contract = JSON.parse(await readFile(process.argv[2], 'utf8'));
const scenarios = contract.scenarios;
if (!Array.isArray(scenarios) || scenarios.length < 1 || scenarios.length > 10 ||
    new Set(scenarios.map(s => s.scenario_id)).size !== scenarios.length) throw Error('Invalid approved batch');
const canonical = v => Array.isArray(v) ? '[' + v.map(canonical).join(',') + ']' :
  v !== null && typeof v === 'object' ?
    '{' + Object.keys(v).sort().map(k => JSON.stringify(k)+':'+canonical(v[k])).join(',') + '}' : JSON.stringify(v);
const sha = execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const runId = scenarios[0].run_id;
const digest = createHash('sha256').update(canonical(scenarios)).digest('hex');
if (typeof runId !== 'string' || !/^[a-f0-9-]{36}$/.test(runId) ||
    contract.artifact_prefix !== 'prd-results-' + runId + '-' + framework + '-' + digest ||
    sha !== process.env.GITHUB_SHA ||
    scenarios.some(s => s.run_id !== runId || s.revision !== sha ||
      s.repository !== process.env.GITHUB_REPOSITORY?.toLowerCase() || s.framework !== framework ||
      !/^REQ-[0-9]{3,}-(POSITIVE|NEGATIVE|EDGE_CASE)$/.test(s.scenario_id) ||
      !/^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*(\/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*)*\.html$/.test(s.preview_file))) {
  throw Error('Approval contract does not match pinned checkout');
}
const pages = new Map();
for (const s of scenarios) if (!pages.has(s.preview_file))
  pages.set(s.preview_file,execFileSync('git',['show',sha+':'+s.preview_file],{maxBuffer:2*1024*1024}));
const server = http.createServer((req,res)=>{
  let file;
  try { file = decodeURIComponent(new URL(req.url,'http://localhost').pathname.slice(1)); }
  catch { res.writeHead(400).end(); return; }
  if (!pages.has(file)) { res.writeHead(404).end(); return; }
  res.setHeader('Content-Type','text/html; charset=utf-8');
  res.setHeader('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'");
  res.end(pages.get(file));
});
await new Promise((ok,fail)=>server.once('error',fail).listen(0,'127.0.0.1',ok));
try {
  const baseURL = 'http://127.0.0.1:' + server.address().port;
  await mkdir('results',{recursive:true});
  const dir = await mkdtemp('results/approved-');
  const results = [];
  for (const [i,s] of scenarios.entries()) {
    const assertions = [{test_id:s.test_id,expected_text:s.expected_text},...(s.additional_assertions??[])];
    if (!assertions.length || assertions.length>10 || assertions.some(a =>
      typeof a.test_id !== 'string' || !/^[a-zA-Z0-9_-]{1,100}$/.test(a.test_id) ||
      typeof a.expected_text !== 'string' || !a.expected_text.trim() ||
      a.expected_text.trim() !== a.expected_text || a.expected_text.length>1000))
      throw Error('Invalid approved assertion');
    const steps = [['open','/'+s.preview_file]];
    if (!Array.isArray(s.interactions??[]) || (s.interactions??[]).length>16)
      throw Error('Invalid approved interactions');
    for (const action of s.interactions??[]) {
      if (action.action==='reload' && Object.keys(action).length===1) steps.push(['reload']);
      else if (action.action==='click' && Object.keys(action).length===2 &&
        /^[a-zA-Z0-9_-]{1,100}$/.test(action.test_id)) steps.push(['click',action.test_id]);
      else if (action.action==='text' && Object.keys(action).length===3 &&
        /^[a-zA-Z0-9_-]{1,100}$/.test(action.test_id) &&
        typeof action.expected_text==='string' && action.expected_text.trim()===action.expected_text &&
        action.expected_text.length>0 && action.expected_text.length<=1000)
        steps.push(['text',action.test_id,action.expected_text]);
      else throw Error('Invalid approved interaction');
    }
    steps.push(...assertions.map(a=>['text',a.test_id,a.expected_text]));
    const file = resolve(dir,'approved-'+i+(framework==='cypress'?'.cy.js':'.spec.ts'));
    await writeFile(file,generate(framework,s.scenario_id,steps));
    let status='blocked';
    try {
      if (framework==='cypress') {
        const {default:cypress}=await import('cypress');
        const output=await cypress.run({spec:file,project:process.cwd(),testingType:'e2e',
          config:{baseUrl:baseURL,video:false,
          e2e:{specPattern:file,supportFile:false},
          screenshotsFolder:resolve(dir,'screenshots'),trashAssetsBeforeRuns:false},
          env:{},headed:false,browser:'electron'});
        const test=output.runs?.[0]?.tests?.[0];
        status = output.runs?.length === 1 && output.runs[0].tests?.length === 1 && !output.runs[0].error
          ? test?.state==='passed'?'passed':test?.state==='failed'?'failed':'blocked'
          : 'blocked';
      } else {
        const {createDriver}=await import('./selenium.mjs');
        const driver=await createDriver();
        try {
          const generated=await import(pathToFileURL(file));
          try { await generated.run(driver,baseURL); status='passed'; }
          catch(e) { status='failed'; console.error(e.message); }
        } finally { await driver.quit(); }
      }
    } catch(e) { console.error(e.message); }
    results.push({scenario_id:s.scenario_id,requirement_id:s.requirement_id,status});
  }
  await mkdir('approved-evidence',{recursive:true});
  await writeFile('approved-evidence/results.json',JSON.stringify({results}));
  if (process.env.GITHUB_OUTPUT) await appendFile(process.env.GITHUB_OUTPUT,
    'name='+contract.artifact_prefix+'-a'+process.env.GITHUB_RUN_ATTEMPT+'\n');
  for(const r of results) console.log(r.scenario_id,r.status);
  if(results.some(r=>r.status!=='passed')) process.exitCode=1;
} finally { server.close(); }

