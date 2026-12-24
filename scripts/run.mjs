import {execute, frameworks, generate} from './adapters.mjs';
import {readFile,mkdir,writeFile,mkdtemp} from 'node:fs/promises';
import http from 'node:http';
import {resolve} from 'node:path';
import {parseArgs} from 'node:util';
import {criteria,validate} from './core.mjs';
import {filePath} from './page.mjs';

const {values:{page:pageFile},positionals}=parseArgs({allowPositionals:true,options:{page:{type:'string'}}});
const [prdFile='examples/feature.md',planFile='examples/plan.json']=positionals;
if(pageFile&&process.env.TARGET_URL)throw Error('Use either --page or TARGET_URL, not both.');
await mkdir('results',{recursive:true});
const out=await mkdtemp('results/run-');
const texts=criteria(await readFile(prdFile,'utf8'));
const reviewed = JSON.parse(await readFile(planFile,'utf8'));
const framework = process.env.TEST_FRAMEWORK || reviewed.framework || 'playwright';
if (!frameworks.includes(framework)) throw Error('Unknown test framework: ' + framework);
const plan = reviewed.requirements;
if(!Array.isArray(plan)||plan.length!==texts.length||plan.some((r,i)=>r.text!==texts[i]))throw Error('Plan and PRD differ. Review the current requirements.');
let server;
const results=[];
try{
  let baseURL=process.env.TARGET_URL;
  if(!baseURL){
    const pages=pageFile?{[filePath(pageFile)]:await readFile(pageFile)}
      :{'/':await readFile('demo/index.html'),'/quote.html':await readFile('demo/quote.html')};
    server=http.createServer((req,res)=>{
      const body=pages[new URL(req.url,'http://demo.local').pathname];
      res.writeHead(body?200:404,{'Content-Type':'text/html; charset=utf-8'});
      res.end(body??'Page not found');
    });
    await new Promise(r=>server.listen(0,'127.0.0.1',r));
    baseURL='http://127.0.0.1:'+server.address().port;
  }
  for(const [i,row] of plan.entries()){
    const id='AC-'+(i+1);
    const item={id,requirement:row.text,framework,status:'Needs review',...(typeof row.note==='string'&&row.note&&{note:row.note})};results.push(item);
    if(row.approved!==true)continue;
    try {
      validate(row.steps);
      const filename = id + (framework === 'cypress' ? '.cy.ts' : '.spec.ts');
      const file = resolve(out, filename);
      await writeFile(file, generate(framework, id, row.steps));
      item.test = filename;
      const outcome = await execute(framework, file, baseURL, out, id);
      Object.assign(item, outcome, {status: outcome.detail ? 'Failed' : 'Passed'});
    } catch (error) {
      item.status = 'Runner error';
      item.detail = error.message;
    }
  }
}finally{server?.close();}
const report=['# Feature test results — ' + framework,'', 'Commit: '+(process.env.GITHUB_SHA||'local working tree'),'',...results.flatMap(r=>['## '+r.id+' — '+r.status,'',r.requirement,'',...(r.test?['[Generated test]('+r.test+')','']:[]),...(r.note?['    Note: '+r.note.replace(/\s+/g,' '),'']:[]),...(r.detail?['    '+r.detail.split('\n').join('\n    '),'']:[]),...(r.screenshot?['[Failure screenshot]('+r.screenshot+')','']:[])])].join('\n');
await writeFile(out+'/report.md',report);await writeFile(out+'/results.json',JSON.stringify(results,null,2));
console.log(out,results.map(r=>r.id+' '+r.status).join(', '));
if(results.some(r=>r.status!=='Passed'))process.exitCode=1;
