import React, { useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { validate } from '../scripts/core.mjs';
import './review.css';

type Scenario = { text: string; steps: unknown; approved: boolean };
type Editor = Scenario & { source: string };
type Framework = 'playwright' | 'cypress' | 'selenium';

function editors(scenarios: Scenario[]): Editor[] {
  return scenarios.map(row => ({ ...row, approved: false, source: JSON.stringify(row.steps, null, 2) }));
}

async function request(url: string, init?: RequestInit) {
  const response = await fetch(url, init);
  if (!response.ok) throw Error(await response.text() || response.statusText);
  return response;
}

function App() {
  const [prd, setPrd] = useState('');
  const [context, setContext] = useState('');
  const [framework, setFramework] = useState<Framework>('playwright');
  const [rows, setRows] = useState<Editor[]>([]);
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const revision = useRef(0);

  function invalidate() {
    revision.current++;
    setRows([]);
    setBusy(false);
    setNotice('');
  }

  async function load(mode: 'demo' | 'draft' | File) {
    invalidate();
    const version = revision.current;
    setBusy(true);
    try {
      if (typeof mode !== 'string') {
        const contents = await mode.text();
        if (version === revision.current) setPrd(contents);
        return;
      }
      if (mode === 'demo') {
        const [markdown, plan] = await Promise.all([
          request('/feature.md').then(r => r.text()),
          request('/plan.json').then(r => r.json())
        ]);
        if (version !== revision.current) return;
        setPrd(markdown);
        setContext('');
        setRows(editors(plan.requirements));
      } else {
        const response = await request('/draft', {method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({prd, context})});
        const data = await response.json();
        if (version === revision.current) setRows(editors(data));
      }
    } catch (error) {
      if (version === revision.current) setNotice(error instanceof Error ? error.message : 'Unable to load the plan.');
    } finally {
      if (version === revision.current) setBusy(false);
    }
  }

  function update(index: number, changes: Partial<Editor>) {
    setRows(previous => previous.map((row, i) => i === index ? {...row, ...changes} : row));
    setNotice('');
  }

  function approve(index: number, checked: boolean) {
    if (!checked) return update(index, {approved:false});
    try {
      const steps: unknown = JSON.parse(rows[index].source);
      validate(steps);
      update(index, {steps, approved:true});
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Check the test steps.');
    }
  }

  function download() {
    const requirements = rows.map(({text, steps, approved, source}) => {
      if (approved) return {text, steps, approved};
      try { return {text, steps:JSON.parse(source), approved}; }
      catch { throw Error('Fix the scenario JSON before downloading.'); }
    });
    const url = URL.createObjectURL(new Blob([JSON.stringify({framework, requirements}, null, 2)], {type:'application/json'}));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'plan.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return <main>
    <header><h1>Feature test review</h1><button type="button" disabled={busy} onClick={() => void load('demo')}>Load demo</button></header>
    <section aria-label="Plan inputs">
      <div className="settings"><label>Test framework<select value={framework} onChange={e => setFramework(e.target.value as Framework)}>
        <option value="playwright">Playwright</option><option value="cypress">Cypress</option><option value="selenium">Selenium</option>
      </select></label><label>Upload Markdown PRD<input type="file" accept=".md,.txt" onChange={e => {const file = e.target.files?.[0]; if (file) void load(file);}}/></label></div>
      <label>Requirements<textarea rows={6} value={prd} onChange={e => {invalidate(); setPrd(e.target.value);}}/></label>
      <label>Feature paths and test IDs<textarea rows={2} value={context} onChange={e => {invalidate(); setContext(e.target.value);}}/></label>
      <button className="primary" disabled={busy || !prd.trim()} onClick={() => void load('draft')}>{busy ? 'Loading…' : 'Draft plan'}</button>
    </section>
    {rows.length > 0 && <section aria-label="Scenario review"><h2>Review scenarios</h2><p>{rows.filter(row => row.approved).length} of {rows.length} approved</p>
      {rows.map((row,i) => <article key={row.text}><h3>{row.text}</h3><label>Test steps<textarea rows={5} value={row.source} onChange={e => update(i,{source:e.target.value, approved:false})}/></label>
        <label className="check"><input type="checkbox" checked={row.approved} onChange={e => approve(i,e.target.checked)}/>Approve these steps</label></article>)}
      <button className="primary" onClick={() => {try {download();} catch(error) {setNotice(String(error));}}}>Download reviewed plan</button></section>}
    <output role="status">{notice}</output>
  </main>;
}
createRoot(document.getElementById('root')!).render(<App/>);
