import {useState} from 'react';
import type {Editor} from '../types';
import {readSteps} from '../steps';
import {ScenarioEditor} from './ScenarioEditor';

interface Props {
  rows:Editor[];
  edit:(index:number,source:string)=>void;
  approve:(index:number,checked:boolean)=>void;
  download:()=>void;
}
export function ScenarioReview({rows,edit,approve,download}:Props) {
  const [search,setSearch]=useState('');
  const [filter,setFilter]=useState('all');
  const [selection,setSelection]=useState('');
  const approved=rows.filter(row=>row.approved).length;
  const filtered=rows.map((row,index)=>({row,index})).filter(({row})=>
    row.text.toLowerCase().includes(search.toLowerCase()) &&
    (filter==='all'||(filter==='approved')===row.approved));
  const selected=filtered.find(({row})=>row.text===selection)??filtered[0];
  return <section id="scenarios" className="scenario-panel" aria-label="Scenario review">
    <div className="panel-heading"><div><h2>Review scenarios</h2><p>{approved} of {rows.length} approved</p></div>
      <button className="primary" data-tour="download" onClick={download} disabled={!rows.length}>Download reviewed plan <span aria-hidden="true">↗</span></button>
    </div>
    {rows.length>0 ? <>
      <div className="scenario-filters">
        <label className="search-field"><span className="sr-only">Search scenarios</span>
          <input type="search" placeholder="Search requirements…" value={search} onChange={event=>setSearch(event.target.value)}/></label>
        <label className="sr-only" htmlFor="scenario-filter">Review status</label>
        <select id="scenario-filter" value={filter} onChange={event=>setFilter(event.target.value)}>
          <option value="all">All statuses</option><option value="review">Needs review</option><option value="approved">Approved</option>
        </select>
      </div>
      <div className="scenario-table-wrap"><table className="scenario-table">
        <thead><tr><th scope="col">Requirement</th><th scope="col">Steps</th><th scope="col">Review</th></tr></thead>
        <tbody>{filtered.map(({row,index})=><tr key={row.text} className={selected?.index===index?'selected':''}>
          <td><button className="requirement-button" aria-pressed={selected?.index===index} onClick={()=>setSelection(row.text)}>
            <span className="case-id">AC-{index+1}</span><span>{row.text}</span>
          </button></td>
          <td>{readSteps(row.source,'draft')?.length??'—'}</td>
          <td><span className={'status '+(row.approved?'pass':'review')}>{row.approved?'Approved':'Needs review'}</span></td>
        </tr>)}</tbody>
      </table></div>
      {!filtered.length&&<div className="empty-inline">No scenarios match your search and status filter.</div>}
      {selected&&<ScenarioEditor scenario={selected.row} first={selected.index===0}
        onEdit={source=>edit(selected.index,source)} onApproval={checked=>approve(selected.index,checked)}/>}
    </> : <div className="empty-state">
      <span className="empty-mark" aria-hidden="true">✓</span>
      <h3>Your review starts here</h3>
      <p>Add acceptance criteria and draft a plan, or load the demo to explore the editor.</p>
    </div>}
  </section>;
}
