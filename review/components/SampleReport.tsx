import { useEffect, useState } from 'react';
import { request } from '../api';

interface Result { id: string; requirement: string; status: string; test?: string; code?: string; detail?: string; screenshot?: string }
interface Run { title: string; summary: string; framework: string; results: Result[] }

// Recorded Playwright runs of the bundled example, shown in the public demo.
export function SampleReport() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [active, setActive] = useState(0);
  const [error, setError] = useState('');
  useEffect(() => {
    request('/sample-report.json').then(r => r.json()).then(data => setRuns(data.runs)).catch(() => setError('Sample report unavailable.'));
  }, []);
  if (error) return <section aria-label="Sample test report"><p>{error}</p></section>;
  if (!runs.length) return null;
  const run = runs[active];
  return <section aria-label="Sample test report" className="report" data-tour="report">
    <h2>Sample test report</h2>
    <p>What happens after approval: the approved plan was run with {run.framework}. These are real recorded results.</p>
    <nav aria-label="Recorded runs">
      {runs.map((r, i) => <button key={r.title} aria-pressed={i === active} onClick={() => setActive(i)}>{r.title}</button>)}
    </nav>
    <p className="report-summary">{run.summary}</p>
    {run.results.map(result => <article key={result.id}>
      <h3><span className={'status ' + (result.status === 'Passed' ? 'pass' : 'fail')}>{result.status}</span> {result.id}</h3>
      <p>{result.requirement}</p>
      {result.detail && <pre className="detail">{result.detail}</pre>}
      {result.screenshot && <img src={result.screenshot} alt={'Failure screenshot for ' + result.id} loading="lazy" />}
      {result.code && <details><summary>Generated {run.framework} test ({result.test})</summary><pre>{result.code}</pre></details>}
    </article>)}
  </section>;
}
