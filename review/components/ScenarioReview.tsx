import {useState} from 'react';
import type {Editor} from '../types';
import {ScenarioEditor} from './ScenarioEditor';

interface Props {
  rows: Editor[];
  edit: (index: number, source: string) => void;
  approve: (index: number, checked: boolean) => void;
}
export function ScenarioReview({rows, edit, approve}: Props) {
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [selection, setSelection] = useState('');
  const approved = rows.filter(row => row.approved).length;
  const filtered = rows.map((row, index) => ({row, index})).filter(({row}) =>
    row.text.toLowerCase().includes(search.toLowerCase()) &&
    (filter === 'all' || (filter === 'approved') === row.approved));
  const selected = filtered.find(({row}) => row.text === selection) ?? filtered[0];
  // The next requirement still waiting, wrapping round to the start of the list.
  const waiting = selected && [...filtered.filter(({index}) => index > selected.index), ...filtered]
    .find(({row, index}) => !row.approved && index !== selected.index);
  function select(text: string) {
    setSelection(text);
    // On a phone the test sits below the list, so bring it into view.
    requestAnimationFrame(() => {
      const detail = document.getElementById('scenario-detail');
      const top = detail?.getBoundingClientRect().top ?? 100;
      if (top < 0 || top > window.innerHeight * .7) detail?.scrollIntoView();
    });
  }
  return <section id="scenarios" className="stage" aria-label="Scenario review">
    <div className="stage-heading"><h2>Review and approve each test</h2>
      <p>{rows.length ? 'Check that the steps really prove the requirement, then approve them. ' + approved + ' of ' + rows.length + ' approved.'
        : 'Your requirements will appear here with the steps that test them.'}</p></div>
    {rows.length > 0 && <div className="review-grid">
      <div className="review-list">
        <div className="scenario-filters">
          <label><span className="sr-only">Search scenarios</span>
            <input type="search" placeholder="Search requirements" value={search} onChange={event => setSearch(event.target.value)}/></label>
          <label><span className="sr-only">Review status</span>
            <select aria-label="Review status" value={filter} onChange={event => setFilter(event.target.value)}>
              <option value="all">All</option><option value="review">Needs review</option><option value="approved">Approved</option>
            </select></label>
        </div>
        <ul className="scenario-list">{filtered.map(({row, index}) => <li key={row.text}>
          <button aria-pressed={selected?.index === index} onClick={() => select(row.text)}>
            <span className="case-id">AC-{index + 1}</span><span className="case-text">{row.text}</span>
            <span className={'status ' + (row.approved ? 'pass' : 'review')}>{row.approved ? 'Approved' : 'Needs review'}</span>
          </button>
        </li>)}</ul>
        {!filtered.length && <p className="empty-inline">No requirements match. Clear the search or choose All.</p>}
      </div>
      {selected && <ScenarioEditor key={selected.row.text} scenario={selected.row} id={'AC-' + (selected.index + 1)}
        onEdit={source => edit(selected.index, source)} onApproval={checked => approve(selected.index, checked)}
        onNext={waiting && (() => select(waiting.row.text))}/>}
    </div>}
  </section>;
}
