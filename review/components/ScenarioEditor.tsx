import {useState} from 'react';
import type {Editor} from '../types';
import {readSteps, type EditableStep} from '../steps';
import {StepBuilder} from './StepBuilder';

interface Props {
  id: string;
  scenario: Editor;
  onEdit: (source: string) => void;
  onApproval: (approved: boolean) => void;
  onNext?: () => void;
}

/** One step the way a reviewer would say it out loud. */
function Sentence({step: {action, target, expected}}: {step: EditableStep}) {
  const item = <code>{target}</code>;
  const value = <strong>{expected}</strong>;
  switch (action) {
    case 'open': return <>Open {item}</>;
    case 'click': return <>Click {item}</>;
    case 'fill': return <>Type {value} into {item}</>;
    case 'select': return <>Choose {value} in {item}</>;
    case 'check': return <>Tick {item}</>;
    case 'reload': return <>Refresh the page</>;
    case 'text': return <>Check that {item} says {value}</>;
    case 'hidden': return <>Check that {item} is not shown</>;
  }
}

export function ScenarioEditor({id, scenario, onEdit, onApproval, onNext}: Props) {
  const steps = readSteps(scenario.source, 'draft');
  const [editing, setEditing] = useState(!steps?.length);
  return <article id="scenario-detail" className="scenario-detail" data-tour="scenario" aria-label={'Test for ' + id}>
    <p className="case-id">{id}</p>
    <h3><span className="requirement-text">{scenario.text}</span></h3>
    {editing || !steps ? <StepBuilder source={scenario.source} onChange={onEdit}/> :
      <ol className="step-sentences">{steps.map((step, index) =>
        <li key={index} className={step.action === 'text' || step.action === 'hidden' ? 'assertion' : ''}><Sentence step={step}/></li>)}</ol>}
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
