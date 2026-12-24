import { useEffect, useRef, useState } from 'react';
import { FrameworkSelect } from '../components/FrameworkSelect';
import type { Framework } from '../types';
import { api, runDetail } from './api';
import type { Run, RunDetail, Snapshot } from './types';
import { RequirementReview } from './RequirementReview';
import { ScenarioApproval } from './ScenarioApproval';
import { ExecutionReport } from './ExecutionReport';
import { Writeback } from './Writeback';
import {RunHistory} from './RunHistory';
import {Traceability} from './Traceability';
import { GitHubConnect } from './GitHubConnect';
import { parseRepository } from './repository';

export function Workspace() {
  const [enabled,setEnabled] = useState<boolean>();
  const [runs,setRuns] = useState<Run[]>([]);
  const [detail,setDetail] = useState<RunDetail>();
  const [prd,setPrd] = useState('');
  const [repository,setRepository] = useState('');
  const [framework,setFramework] = useState<Framework>('playwright');
  const [busy,setBusy] = useState(false);
  const [notice,setNotice] = useState('');
  const creation = useRef<{body:string;key:string} | undefined>(undefined);
  const [resume,setResume] = useState('');
  const [generation,setGeneration] = useState(0);
  const [connected,setConnected] = useState<string[]>([]);

  useEffect(() => {
    let live = true;
    void api<{workspace_enabled:boolean}>('workspace/config')
      .then(async config => {
        if (live) setEnabled(config.workspace_enabled);
        if (config.workspace_enabled) {
          const recent = await api<Run[]>('workspace/runs');
          if (live) setRuns(recent);
        }
      }).catch(error => {if(live) setNotice(error.message);});
    return () => {live=false;};
  },[]);

  async function perform(action:()=>Promise<void>) {
    setBusy(true); setNotice('');
    try {await action();} catch(error) {setNotice(error instanceof Error ? error.message : 'Request failed.');}
    finally {setBusy(false);}
  }
  async function refresh(id:string) {
    const current = await runDetail(id);
    setDetail(current); setGeneration(value=>value+1);
    setRuns(await api<Run[]>('workspace/runs'));
  }
  async function saveScenario(scenarioId:string,payload:unknown) {
    await perform(async()=>{
      if (!detail) return;
      await api('orchestration/runs/'+detail.run.id+'/'+detail.run.framework+'/'+scenarioId+'/approval','PUT',payload);
      await refresh(detail.run.id);
    });
  }
  async function verify(snapshot:Snapshot,workflowId:number,artifactId:number) {
    await perform(async()=>{
      if (!detail) return;
      await api('workspace/runs/'+detail.run.id+'/scenarios/'+snapshot.scenario_id+'/approved/'+snapshot.revision+'/report','POST',
        {workflow_run_id:workflowId,artifact_id:artifactId});
      await refresh(detail.run.id);
    });
  }

  if(enabled===undefined) return <p role="status">{notice || 'Loading workspace…'}</p>;
  if(!enabled) return <section><h2>Saved workspace setup</h2><p>Enable the private sign-in and orchestration service, configure PostgreSQL, and apply the schema migrations to use saved runs.</p></section>;
  return <div className="workspace">
    <GitHubConnect busy={busy} perform={perform} onRepositories={setConnected}/>
    <section><h2>Start a saved run</h2>
      <form onSubmit={event=>{
        event.preventDefault();
        void perform(async()=>{
          const payload = {prd,framework,repository:parseRepository(repository)};
          const body = JSON.stringify(payload);
          if (creation.current?.body !== body) creation.current = {body,key:crypto.randomUUID()};
          const run=await api<Run>('orchestration/runs','POST',payload,
            {'Idempotency-Key':creation.current.key});
          await refresh(run.id);
        });
      }}>
        <fieldset disabled={busy}>
          <FrameworkSelect value={framework} onChange={setFramework}/>
          <label>GitHub repository<input required list="connected-repositories" placeholder="https://github.com/owner/repo"
            autoComplete="off" value={repository} onChange={e=>setRepository(e.target.value)}/></label>
          <datalist id="connected-repositories">{connected.map(name=><option key={name} value={name}/>)}</datalist>
          <p className="field-hint">Paste the repository link, or pick a connected one. The test cases are added there as a draft pull request.</p>
          <label>Upload PRD<input type="file" accept=".md,.txt" onChange={event=>{
            const file=event.target.files?.[0];
            if(file) void perform(async()=>{if(file.size>50000) throw Error('Choose a PRD smaller than 50,000 bytes.');setPrd(await file.text());});
          }}/></label>
          <label>Saved run requirements<textarea required maxLength={50000} rows={6} value={prd} onChange={e=>setPrd(e.target.value)}/></label>
          <button className="primary">Analyze and save run</button>
        </fieldset>
      </form>
    </section>
    <section><h2>Resume a run</h2>
      <form onSubmit={event=>{event.preventDefault();void perform(()=>refresh(resume));}}>
        <fieldset disabled={busy}>
          <label>Run UUID<input required pattern="[0-9a-f-]{36}" value={resume} onChange={e=>setResume(e.target.value)}/></label>
          <button>Load saved run</button>
        </fieldset>
      </form>
    </section>
    <RunHistory runs={runs} busy={busy} selected={detail?.run.id}
      open={id=>void perform(()=>refresh(id))}
      reload={()=>void perform(async()=>setRuns(await api<Run[]>('workspace/runs')))}/>
    <p role="status">{busy ? 'Saving or loading…' : notice}</p>
    {detail && <>
      <section><h2>Run {detail.run.id}</h2><p>{detail.run.repository} · {detail.run.framework} · {detail.run.status}</p>{detail.run.error && <p role="alert">{detail.run.error}</p>}</section>
      <Traceability detail={detail}/>
      <RequirementReview key={detail.run.id+generation} detail={detail} busy={busy}
        save={decisions=>void perform(async()=>{
          await api('orchestration/runs/'+detail.run.id+'/requirements/review','PUT',{decisions});await refresh(detail.run.id);
        })}
        approve={()=>void perform(async()=>{
          await api('orchestration/runs/'+detail.run.id+'/approval','POST',{approved:true});await refresh(detail.run.id);
        })}/>
      {detail.run.status==='approved' && <section><h2>Approve executable scenarios</h2>
        <p>Specify the inputs and assertions for each planned scenario before saving its approval.</p>
        {detail.scenarios.map(scenario=><ScenarioApproval key={detail.run.id+scenario.scenario_id} scenario={scenario} busy={busy} save={saveScenario}/>)}
      </section>}
      <ExecutionReport detail={detail} busy={busy} verify={verify}/>
      {detail.run.status==='approved' && detail.approvals.length>0 &&
        <Writeback key={detail.run.id+generation} detail={detail} busy={busy} perform={perform}/>}
    </>}
  </div>;
}
