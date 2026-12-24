import { useRef, useState } from 'react';
import { validate } from '../scripts/core.mjs';
import type { Editor, Framework, Scenario } from './types';
import { request } from './api';

const SAMPLES = {
  insurance: ['/home-insurance.md', '/home-insurance-plan.json'],
  orders: ['/feature.md', '/plan.json'],
} as const;

function editors(scenarios: Scenario[]): Editor[] {
  return scenarios.map(row => ({ ...row, approved: false, source: JSON.stringify(row.steps, null, 2) }));
}

export function useReviewPlan() {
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

  async function load(mode: keyof typeof SAMPLES | 'draft' | File) {
    invalidate();
    const version = revision.current;
    setBusy(true);
    try {
      if (typeof mode !== 'string') {
        const contents = await mode.text();
        if (version === revision.current) setPrd(contents);
        return;
      }
      if (mode !== 'draft') {
        const [requirements, steps] = SAMPLES[mode];
        const [markdown, plan] = await Promise.all([
          request(requirements).then(r => r.text()),
          request(steps).then(r => r.json())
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

  return {
    prd, context, framework, rows, notice, busy, setFramework, load, approve,
    changeRequirements(value: string) { invalidate(); setPrd(value); },
    changeContext(value: string) { invalidate(); setContext(value); },
    edit(index: number, source: string) { update(index, {source, approved:false}); },
    save() {
      try { download(); setNotice(''); }
      catch (error) { setNotice(error instanceof Error ? error.message : 'Unable to download the plan.'); }
    }
  };
}
