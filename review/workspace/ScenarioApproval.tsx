import { useState } from 'react';
import { StepBuilder } from '../components/StepBuilder';
import type { PlannedScenario } from './types';

interface Props {
  scenario: PlannedScenario;
  busy: boolean;
  save: (scenarioId: string, payload: unknown) => Promise<void>;
}
export function ScenarioApproval({scenario,busy,save}: Props) {
  const [revision,setRevision] = useState('');
  const [file,setFile] = useState('');
  const [testId,setTestId] = useState('');
  const [expected,setExpected] = useState('');
  const [steps,setSteps] = useState('[]');
  const [error,setError] = useState('');
  return <article>
    <h3>{scenario.scenario_id}</h3><p>{scenario.objective}</p>
    <p>{scenario.requirement}</p>
    <form onSubmit={event => {
      event.preventDefault(); setError('');
      try {
        const interactions: unknown = JSON.parse(steps);
        if (!Array.isArray(interactions)) throw Error('Use a JSON array of interactions.');
        void save(scenario.scenario_id,{revision,preview_file:file,test_id:testId,expected_text:expected,interactions});
      } catch (failure) { setError(failure instanceof Error ? failure.message : 'Check the interaction steps.'); }
    }}>
      <fieldset disabled={busy}>
        <label>Git commit SHA<input required pattern="[0-9a-f]{40}" value={revision} onChange={e=>setRevision(e.target.value)}/></label>
        <label>HTML preview file<input required placeholder="demo/index.html" value={file} onChange={e=>setFile(e.target.value)}/></label>
        <label>Final test ID<input required pattern="[a-zA-Z0-9_-]{1,100}" value={testId} onChange={e=>setTestId(e.target.value)}/></label>
        <label>Expected visible text<input required maxLength={1000} value={expected} onChange={e=>setExpected(e.target.value)}/></label>
        <StepBuilder source={steps} onChange={setSteps} format="interaction" label="Approved interactions"/>
        <p>Use ordered click, reload, or text steps. The saved approval binds this exact content to the commit.</p>
        <button>Approve and save scenario</button>
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}
  </article>;
}

