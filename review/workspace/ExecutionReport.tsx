import { useState } from 'react';
import type { EvidenceReport, RunDetail, Snapshot } from './types';
import { downloadJson } from './api';

interface Props {
  detail: RunDetail;
  busy: boolean;
  verify: (snapshot: Snapshot, workflowId: number, artifactId: number) => Promise<void>;
}
function VerifyForm({snapshot,busy,verify}: {snapshot:Snapshot;busy:boolean;verify:Props['verify']}) {
  const [workflow,setWorkflow] = useState('');
  const [artifact,setArtifact] = useState('');
  return <form onSubmit={event => {
    event.preventDefault();
    void verify(snapshot,Number(workflow),Number(artifact));
  }}>
    <fieldset disabled={busy}>
      <label>GitHub Actions run ID<input type="number" min="1" step="1" required value={workflow} onChange={e=>setWorkflow(e.target.value)}/></label>
      <label>GitHub artifact ID<input type="number" min="1" step="1" required value={artifact} onChange={e=>setArtifact(e.target.value)}/></label>
      <button>Verify and save report</button>
    </fieldset>
  </form>;
}
function Report({report}: {report:EvidenceReport}) {
  return <>
    <p>Artifact {report.artifact_id} · {report.framework}</p>
    <p>Artifact integrity {report.artifact_contents_verified ? 'verified' : 'pending'} · Scenario execution {report.generated_test_execution_verified ? 'verified' : 'pending'}</p>
    <dl>{Object.entries(report.producer_reported_outcomes).map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
    <p>Verified coverage across the full plan {report.verified_coverage_pct}%</p>
    <details><summary>Artifact provenance</summary><pre>{JSON.stringify(report,null,2)}</pre></details>
    <button onClick={()=>downloadJson('verified-report-'+report.artifact_id+'.json',report)}>Download verified report</button>
  </>;
}
export function ExecutionReport({detail,busy,verify}: Props) {
  const repository = detail.run.repository;
  const workflow = detail.run.framework === 'playwright' ? 'approved-playwright.yml' : 'approved-framework-batch.yml';
  return <section aria-labelledby="execution-heading">
    <h2 id="execution-heading">Execution and evidence</h2>
    {detail.approvals.length === 0 && <p>Save a scenario approval to prepare its execution.</p>}
    {detail.approvals.map(({scenario,approved_at}) => <article key={scenario.scenario_id+scenario.revision}>
      <h3>{scenario.scenario_id}</h3>
      <p>Approved {new Date(approved_at).toLocaleString()} · <code>{scenario.revision}</code></p>
      <details><summary>Saved approval</summary><pre>{JSON.stringify(scenario,null,2)}</pre></details>
      <p>Run this single scenario in GitHub Actions at the approved commit, then enter its run and artifact IDs.</p>
      {repository && /^[A-Za-z0-9_][A-Za-z0-9_.-]*\/[A-Za-z0-9_][A-Za-z0-9_.-]*$/.test(repository) &&
        <a href={'https://github.com/'+repository+'/actions/workflows/'+workflow} target="_blank" rel="noreferrer">Open execution workflow</a>}
      <p>Run ID <code>{detail.run.id}</code> · Scenario <code>{scenario.scenario_id}</code></p>
      <VerifyForm snapshot={scenario} busy={busy} verify={verify}/>
    </article>)}
    {detail.reports.map(saved => <article key={saved.scenario_id+'-'+saved.receipt.artifact_id}>
      <h3>{saved.scenario_id} · Saved result</h3><Report report={saved.receipt}/>
    </article>)}
  </section>;
}
