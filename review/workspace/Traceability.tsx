import {useId} from 'react';
import type {RunDetail} from './types';
import {traceabilityRows} from './dashboard.mjs';
import {downloadJson} from './api';

export function Traceability({detail}: {detail:RunDetail}) {
  const id=useId();
  const rows=traceabilityRows(detail);
  const scenarioCount=rows.reduce((sum,row)=>sum+row.scenarios.length,0);
  const receiptCount=rows.reduce((sum,row)=>sum+row.receipts.length,0);
  return <section aria-labelledby={id+'heading'}>
    <div className="history-heading"><div><h2 id={id+'heading'}>Requirement traceability</h2>
      <p>{rows.length} requirements · {scenarioCount} planned scenarios · {receiptCount} verified receipts</p></div>
      <button onClick={()=>downloadJson('traceability-'+detail.run.id+'.json',{
        schema:'prd-test-agent/workspace-traceability@1',run_id:detail.run.id,framework:detail.run.framework,rows
      })}>Download traceability</button>
    </div>
    <p>Historical receipts are matched to an approved scenario, commit and framework. They do not establish coverage or passing results for the current code.</p>
    <p>Loaded data includes up to 100 approvals and 50 recent receipts. Missing evidence in this view may exist outside those limits.</p>
    {rows.length ? <div className="traceability-scroll"><table className="traceability-table">
      <thead><tr><th scope="col">Requirement</th><th scope="col">Review</th><th scope="col">Scenarios and approvals</th><th scope="col">Verified evidence</th></tr></thead>
      <tbody>{rows.map(row=><tr key={row.requirement.id}>
        <th scope="row"><strong>{row.requirement.id}</strong><p>{row.requirement.text}</p><small>PRD line {row.requirement.source_line}</small></th>
        <td>{row.review.replaceAll('_',' ')}</td>
        <td>{row.scenarios.length ? <ul>{row.scenarios.map(scenario=><li key={scenario.scenario_id}>
          <code>{scenario.scenario_id}</code>
          <span>{row.approvals.filter(a=>a.scenario.scenario_id===scenario.scenario_id).length} saved approvals</span>
        </li>)}</ul>:<span>No scenarios planned</span>}</td>
        <td>{row.receipts.length ? <details><summary>{row.receipts.length} historical receipts</summary>
          <ul>{row.receipts.map(saved=><li key={saved.scenario_id+saved.revision+saved.receipt.artifact_id}>
            <code>{saved.scenario_id}</code><span>Artifact {saved.receipt.artifact_id} · workflow {saved.receipt.workflow_run_id}</span>
            <code title={saved.revision}>Commit {saved.revision.slice(0,12)}</code>
          </li>)}</ul>
        </details>:<span>No matching verified receipts loaded</span>}</td>
      </tr>)}</tbody>
    </table></div>:<p className="empty-inline">No structured requirements are available for this run.</p>}
    <a href="#execution-heading">Open execution and evidence</a>
  </section>;
}
