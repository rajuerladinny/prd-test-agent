import {useEffect, useState} from 'react';
import {request} from '../api';

interface Result {id: string; requirement: string; status: string; found?: string; detail?: string; screenshot?: string}
interface Run {title: string; results: Result[]}

/** Pick a planted bug and see which requirement catches it. Every result is a recorded Playwright run. */
export function BugExplorer() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [active, setActive] = useState(1);
  const [error, setError] = useState('');
  useEffect(() => {
    let live = true;
    request('/sample-report.json').then(response => response.json())
      .then(data => { if (live) setRuns(data.runs); })
      .catch(() => { if (live) setError('The recorded runs did not load. Refresh the page to try again.'); });
    return () => { live = false; };
  }, []);
  if (error) return <p role="alert">{error}</p>;
  if (!runs.length) return <div className="explorer explorer-loading" role="status">Loading recorded runs…</div>;
  const run = runs[active] ?? runs[0];
  const failed = run.results.filter(result => result.status !== 'Passed');
  return <section className="explorer" aria-labelledby="explorer-title" data-tour="report">
    <div className="explorer-picker">
      <h2 id="explorer-title">Break an insurance quote page</h2>
      <p>Pick a bug a developer might ship by accident. See which requirement catches it.</p>
      <fieldset><legend className="sr-only">Planted bug</legend>
        {runs.map((item, index) => <label key={item.title} className="bug-option">
          <input type="radio" name="planted-bug" checked={index === active} onChange={() => setActive(index)}/>
          <span>{item.title}</span>
        </label>)}
      </fieldset>
    </div>
    <div className="explorer-report" aria-label="Recorded test report">
      <p className={'verdict ' + (failed.length ? 'verdict-fail' : 'verdict-pass')} role="status">
        {failed.length ? 'Release stopped. ' : 'Safe to release. '}
        <span>{run.results.length - failed.length} of {run.results.length} requirements passed.</span></p>
      <ol className="requirement-results">
        {run.results.map(result => <li key={result.id} className={result.status === 'Passed' ? '' : 'caught'}>
          <span className="result-mark" aria-hidden="true">{result.status === 'Passed' ? '✓' : '✕'}</span>
          <div>
            <p><span className="requirement-text">{result.requirement}</span> <span className="sr-only">{result.status}</span></p>
            {result.status !== 'Passed' && <div className="finding">
              <p>{result.found}</p>
              <details><summary>See the evidence</summary>
                {result.detail && <pre>{result.detail}</pre>}
                {result.screenshot && <img src={result.screenshot} width={1280} height={720} alt={'Page at the moment ' + result.id + ' failed'}/>}
              </details>
            </div>}
          </div>
        </li>)}
      </ol>
      <p className="explorer-source">Recorded from real browser runs. The insurer and its prices are invented.</p>
    </div>
  </section>;
}
