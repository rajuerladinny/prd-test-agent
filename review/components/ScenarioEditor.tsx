import type { Editor } from '../types';
import {StepBuilder} from './StepBuilder';

interface Props {
  scenario: Editor;
  first?: boolean;
  onEdit: (source: string) => void;
  onApproval: (approved: boolean) => void;
}
export function ScenarioEditor({scenario,first,onEdit,onApproval}: Props) {
  return <article className="scenario-detail" data-tour={first?'scenario':undefined}>
    <div className="subheading"><h3>Scenario details</h3>
      <span className={'status '+(scenario.approved?'pass':'review')}>{scenario.approved?'Approved':'Needs review'}</span>
    </div>
    <p className="scenario-requirement">{scenario.text}</p>
    <StepBuilder source={scenario.source} onChange={onEdit}/>
    <label className="approval-control" data-tour={first?'approve':undefined}>
      <input type="checkbox" checked={scenario.approved} onChange={event=>onApproval(event.target.checked)}/>
      <span>Approve these steps<small>Editing any step clears this approval.</small></span>
    </label>
  </article>;
}
