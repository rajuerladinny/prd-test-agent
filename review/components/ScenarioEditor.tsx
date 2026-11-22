import { useId } from 'react';
import type { Editor } from '../types';

interface Props {
  scenario: Editor;
  first?: boolean;
  onEdit: (source: string) => void;
  onApproval: (approved: boolean) => void;
}

export function ScenarioEditor({scenario, first, onEdit, onApproval}: Props) {
  const stepsId = useId();
  return <article data-tour={first ? 'scenario' : undefined}>
    <h3>{scenario.text}</h3>
    <label htmlFor={stepsId}>Test steps</label>
    <textarea id={stepsId} rows={5} value={scenario.source} onChange={event => onEdit(event.target.value)} />
    <label className="check" data-tour={first ? 'approve' : undefined}>
      <input type="checkbox" checked={scenario.approved} onChange={event => onApproval(event.target.checked)} />
      Approve these steps
    </label>
  </article>;
}
