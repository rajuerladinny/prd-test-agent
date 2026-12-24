import {useState} from 'react';
import type {Editor} from '../types';
import {readSteps} from '../steps';
import {StepSentence} from './StepSentence';
import {StepBuilder} from './StepBuilder';

interface Props {
  id: string;
  scenario: Editor;
  onEdit: (source: string) => void;
  onApproval: (approved: boolean) => void;
  onNext?: () => void;
}

export function ScenarioEditor({id, scenario, onEdit, onApproval, onNext}: Props) {
  const steps = readSteps(scenario.source, 'draft');
  const [editing, setEditing] = useState(!steps?.length);
  return <article id="scenario-detail" className="scenario-detail" data-tour="scenario" aria-label={'Test for ' + id}>
    <p className="case-id">{id}</p>
    <h3><span className="requirement-text">{scenario.text}</span></h3>
    {editing || !steps ? <StepBuilder source={scenario.source} onChange={onEdit}/> :
      <ol className="step-sentences">{steps.map((step, index) =>
        <li key={index} className={step.action === 'text' || step.action === 'hidden' ? 'assertion' : ''}><StepSentence step={step}/></li>)}</ol>}
    {steps && steps.length > 0 && <button type="button" className="text-button" onClick={() => setEditing(!editing)}>
      {editing ? 'Finish editing' : 'Edit steps'}</button>}
    <div className="approval-bar" data-tour="approve">
      <label className="approval-control">
        <input type="checkbox" checked={scenario.approved} onChange={event => onApproval(event.target.checked)}/>
        <span>Approve these steps<small>Editing any step clears this approval.</small></span>
      </label>
      {scenario.approved && onNext && <button type="button" onClick={onNext}>Review the next one</button>}
    </div>
  </article>;
}
