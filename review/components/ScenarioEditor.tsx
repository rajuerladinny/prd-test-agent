import type { Editor } from '../types';

interface Props {
  scenario: Editor;
  onEdit: (source: string) => void;
  onApproval: (approved: boolean) => void;
}

export function ScenarioEditor({scenario, onEdit, onApproval}: Props) {
  return <article>
    <h3>{scenario.text}</h3>
    <label>Test steps
      <textarea rows={5} value={scenario.source} onChange={event => onEdit(event.target.value)} />
    </label>
    <label className="check">
      <input type="checkbox" checked={scenario.approved} onChange={event => onApproval(event.target.checked)} />
      Approve these steps
    </label>
  </article>;
}
