import type { Framework } from '../types';
import { FrameworkSelect } from './FrameworkSelect';

interface Props {
  framework: Framework;
  prd: string;
  context: string;
  busy: boolean;
  onFramework: (framework: Framework) => void;
  onFile: (file: File) => void;
  onRequirements: (value: string) => void;
  onContext: (value: string) => void;
  onDraft: () => void;
}

export function RequirementsForm(props: Props) {
  return <section aria-label="Plan inputs">
    <div className="settings">
      <FrameworkSelect value={props.framework} onChange={props.onFramework} />
      <label>Upload Markdown PRD
        <input type="file" accept=".md,.txt" onChange={event => {
          const file = event.target.files?.[0];
          if (file) props.onFile(file);
        }} />
      </label>
    </div>
    <label data-tour="requirements">Requirements
      <textarea rows={6} value={props.prd} onChange={event => props.onRequirements(event.target.value)} />
    </label>
    <label>Feature paths and test IDs
      <textarea rows={2} value={props.context} onChange={event => props.onContext(event.target.value)} />
    </label>
    <button className="primary" disabled={props.busy || !props.prd.trim()} onClick={props.onDraft}>
      {props.busy ? 'Loading…' : 'Draft plan'}
    </button>
  </section>;
}
