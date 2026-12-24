import {useEffect, useRef, useState} from 'react';
import {request} from '../api';
import {StepSentence} from '../components/StepSentence';
import {readSteps, type EditableStep} from '../steps';
import {QuotePreview, type Shown} from './QuotePreview';

interface Result {id: string; requirement: string; status: string; found?: string; detail?: string; screenshot?: string}
interface Run {title: string; follow: string; shown: Shown; results: Result[]}

const STEP_TIME = 520;
const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Replays recorded Playwright runs of the insurance example, with one planted bug at a time. */
export function Replay() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [plan, setPlan] = useState<EditableStep[][]>([]);
  const [active, setActive] = useState(1);
  const [position, setPosition] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [error, setError] = useState('');
  const list = useRef<HTMLOListElement>(null);

  useEffect(() => {
    let live = true;
    Promise.all([request('/sample-report.json').then(r => r.json()), request('/home-insurance-plan.json').then(r => r.json())])
      .then(([report, reviewed]) => {
        if (!live) return;
        setPlan(reviewed.requirements.map((row: {steps: unknown}) => readSteps(JSON.stringify(row.steps), 'draft') ?? []));
        setRuns(report.runs);
      }).catch(() => { if (live) setError('The recorded runs did not load. Refresh the page to try again.'); });
    return () => { live = false; };
  }, []);

  const run = runs[active];
  const steps = run ? plan[Number(run.follow.slice(3)) - 1] : [];
  const failed = run?.results.find(result => result.status !== 'Passed');
  // A failing test stops at the check that did not match.
  const end = failed ? steps.findLastIndex(step => step.action === 'text') + 1 : steps.length;
  const done = steps.length > 0 && position >= end;

  useEffect(() => {
    if (!run || !playing || done) return;
    if (calm()) { setPosition(end); return; }
    const timer = setTimeout(() => setPosition(position + 1), position ? STEP_TIME : 900);
    return () => clearTimeout(timer);
  }, [run, playing, done, position, end]);

  // Keep the current step in sight inside its own list, without moving the page.
  useEffect(() => {
    const box = list.current, item = box?.children[Math.max(0, position - 1)] as HTMLElement | undefined;
    if (box && item) box.scrollTop = item.offsetTop - box.clientHeight / 2;
  }, [position]);

  function start(index: number) { setActive(index); setPosition(0); setPlaying(true); }

  if (error) return <p role="alert">{error}</p>;
  if (!run) return <div className="replay replay-loading" role="status">Loading the recorded runs…</div>;
  const followed = run.results.find(result => result.id === run.follow)!;
  const checked = done ? run.results.length : Math.floor(position / end * run.results.length);
  const passed = run.results.filter(result => result.status === 'Passed').length;
  const verdict = !done ? 'running' : failed ? 'failed' : 'passed';

  return <section className="replay" aria-labelledby="replay-title" data-verdict={verdict}>
    <h2 id="replay-title">Break the quote page. Watch the test catch it.</h2>
    <fieldset className="bugs"><legend className="sr-only">Planted bug</legend>
      {runs.map((item, index) => <label key={item.title}>
        <input type="radio" name="planted-bug" className="sr-only" checked={index === active} onChange={() => start(index)}/>{item.title}
      </label>)}
    </fieldset>
    <div className="replay-window">
      <div className="replay-bar">
        <p className="replay-verdict" role="status">{!done ? 'Testing the page' : failed ? 'Release stopped' : 'Safe to release'}</p>
        {done ? <button type="button" onClick={() => start(active)}>Replay</button> :
          <button type="button" onClick={() => setPlaying(!playing)}>{playing ? 'Pause' : 'Play'}</button>}
        <span className="replay-progress" style={{transform: `scaleX(${end ? Math.min(1, position / end) : 0})`}}/>
      </div>
      <div className="replay-grid">
        <QuotePreview steps={steps.slice(0, position)} shown={run.shown}/>
        <div className="replay-test">
          <p className="replay-following"><span>{run.follow}</span> {followed.requirement}</p>
          <ol ref={list} className="replay-steps" tabIndex={0} aria-label={'Steps for ' + run.follow}>{steps.map((step, index) => {
            const bad = done && failed && index === end - 1;
            const state = bad ? 'bad' : index < position ? 'ok' : index === position && !done ? 'now' : 'later';
            return <li key={index} className={'step-' + state}><StepSentence step={step}/></li>;
          })}</ol>
        </div>
        <div className="replay-report" aria-label="Recorded test report">
          <p className="replay-count">{done ? passed + ' of ' + run.results.length + ' requirements passed.' : checked + ' of ' + run.results.length + ' requirements checked'}</p>
          <ul className="tiles">{run.results.map((result, index) => {
            const state = result === failed ? (done ? 'bad' : 'later') : index < checked ? 'ok' : 'later';
            return <li key={result.id} className={'tile-' + state} title={result.requirement}>{result.id}
              <span className="sr-only">{state === 'ok' ? ' passed' : state === 'bad' ? ' failed' : ' waiting'}</span></li>;
          })}</ul>
          {done && (failed ? <div className="finding">
            <p>{failed.found}</p>
            <details><summary>See the evidence</summary>
              {failed.detail && <pre>{failed.detail}</pre>}
              {failed.screenshot && <img src={failed.screenshot} width={1280} height={720} alt={'Page at the moment ' + failed.id + ' failed'}/>}
            </details>
          </div> : <p className="all-clear">Every requirement in the PRD works. Pick a bug to see what changes.</p>)}
        </div>
      </div>
    </div>
    <p className="replay-source">Replayed from real browser runs, slowed down so you can follow. The insurer and its prices are invented.</p>
  </section>;
}
