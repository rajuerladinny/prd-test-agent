import {useId, useState} from 'react';
import type {Framework} from '../types';
import type {Run} from './types';
import {filterRuns, runStatusLabels} from './dashboard.mjs';

interface Props {
  runs: Run[];
  busy: boolean;
  selected?: string;
  open: (id: string) => void;
  reload: () => void;
}
export function RunHistory({runs,busy,selected,open,reload}: Props) {
  const id=useId();
  const [query,setQuery]=useState('');
  const [framework,setFramework]=useState<Framework|'all'>('all');
  const [status,setStatus]=useState<Run['status']|'all'>('all');
  const visible=filterRuns(runs,query,framework,status);
  return <section aria-labelledby={id+'heading'}>
    <div className="history-heading"><div><h2 id={id+'heading'}>Run history</h2>
      <p>Latest 20 saved runs. Approval status describes review, not test outcomes.</p></div>
      <button disabled={busy} onClick={reload}>Refresh history</button>
    </div>
    <div className="history-filters">
      <label>Search saved runs<input type="search" value={query} placeholder="Repository or run ID" onChange={e=>setQuery(e.target.value)}/></label>
      <label>History framework<select value={framework} onChange={e=>setFramework(e.target.value as Framework|'all')}>
        <option value="all">All frameworks</option><option value="playwright">Playwright</option><option value="cypress">Cypress</option><option value="selenium">Selenium</option>
      </select></label>
      <label>Run review status<select value={status} onChange={e=>setStatus(e.target.value as Run['status']|'all')}>
        <option value="all">All statuses</option>
        {Object.entries(runStatusLabels).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select></label>
    </div>
    <p role="status">{visible.length} of {runs.length} loaded runs</p>
    {visible.length ? <ul className="run-history">{visible.map(run=><li key={run.id}>
      <button disabled={busy} aria-pressed={selected===run.id} onClick={()=>open(run.id)}>
        <span className="history-row"><strong>{run.repository??'Repository not specified'}</strong>
          <span className="status neutral">{runStatusLabels[run.status]}</span></span>
        <span className="history-row"><span>{run.framework} · {run.requirements.length} requirements</span><code>{run.id}</code></span>
      </button>
    </li>)}</ul>:<p className="empty-inline">{runs.length?'No runs match these filters.':'No saved runs yet. Create a run above to begin.'}</p>}
  </section>;
}
