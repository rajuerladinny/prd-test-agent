import {chromium} from 'playwright';
import {readFile,mkdir,writeFile,mkdtemp} from 'node:fs/promises';
import http from 'node:http';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {criteria,validate} from './core.mjs';

const [prdFile='examples/feature.md',planFile='examples/plan.json']=process.argv.slice(2);
await mkdir('results',{recursive:true});
const out=await mkdtemp('results/run-');
const texts=criteria(await readFile(prdFile,'utf8'));
const plan=JSON.parse(await readFile(planFile,'utf8')).requirements;
if(!Array.isArray(plan)||plan.length!==texts.length||plan.some((r,i)=>r.text!==texts[i]))throw Error('Plan and PRD differ. Review the current requirements.');
let server,browser;
const results=[];
function compile([op,a,b]){
  const val=JSON.stringify(a);
  const locator='page.getByTestId('+val+')';
  switch(op){
    case 'open':return 'await page.goto('+val+')';
    case 'reload':return 'await page.reload()';
    case 'click':return 'await '+locator+'.click()';
    case 'hidden':return 'await '+locator+'.waitFor({state:"hidden"})';
    case 'text':return 'await assertText('+locator+', '+JSON.stringify(b)+')';
  }
}
try{
  let baseURL=process.env.TARGET_URL;
  if(!baseURL){
    const html=await readFile('demo/index.html');
    server=http.createServer((req,res)=>{res.setHeader('Content-Type','text/html');res.end(html)});
    await new Promise(r=>server.listen(0,'127.0.0.1',r));
    baseURL='http://127.0.0.1:'+server.address().port;
  }
  for(const [i,row] of plan.entries()){
    const id='AC-'+(i+1);
    const item={id,requirement:row.text,status:'Needs review'};results.push(item);
    if(row.approved!==true)continue;
    let context,page,executing=false;
    try{
      validate(row.steps);
      const source = [
        'import type { Page } from "playwright";',
        'import { assertText } from "../../scripts/assertions.mjs";',
        '',
        'export async function run(page: Page) {',
        ...row.steps.map(step => '  ' + compile(step) + ';'),
        '}',
        ''
      ].join('\n');
      const filename=id+'.spec.ts';await writeFile(out+'/'+filename,source);item.test=filename;
      browser??=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined});
      context=await browser.newContext({baseURL});page=await context.newPage();page.setDefaultTimeout(5000);
      const generated = await import(pathToFileURL(resolve(out,filename)));
      executing=true;
      await generated.run(page);item.status='Passed';
    }catch(error){item.status=executing?'Failed':'Runner error';item.detail=error.message;if(page){try{await page.screenshot({path:out+'/'+id+'.png'});item.screenshot=id+'.png'}catch{}}}
    finally{await context?.close()}
  }
}finally{await browser?.close();server?.close();}
const report=['# Feature test results','', 'Commit: '+(process.env.GITHUB_SHA||'local working tree'),'',...results.flatMap(r=>['## '+r.id+' — '+r.status,'',r.requirement,'',...(r.test?['[Generated test]('+r.test+')','']:[]),...(r.detail?['    '+r.detail.split('\n').join('\n    '),'']:[]),...(r.screenshot?['[Failure screenshot]('+r.screenshot+')','']:[])])].join('\n');
await writeFile(out+'/report.md',report);await writeFile(out+'/results.json',JSON.stringify(results,null,2));
console.log(out,results.map(r=>r.id+' '+r.status).join(', '));
if(results.some(r=>r.status!=='Passed'))process.exitCode=1;
