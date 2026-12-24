import {useId} from 'react';

export type Sample = 'insurance' | 'orders';

interface Props {
  prd: string;
  context: string;
  busy: boolean;
  publicDemo: boolean;
  onFile: (file: File) => void;
  onSample: (sample: Sample) => void;
  onRequirements: (value: string) => void;
  onContext: (value: string) => void;
  onDraft: () => void;
}
export function RequirementsForm(props: Props) {
  const id = useId();
  return <section id="requirements" className="stage" aria-labelledby={id + 'title'}>
    <div className="stage-heading"><h2 id={id + 'title'}>Add the requirements</h2>
      <p>Write one bullet for each thing the feature must do, under a heading called “Acceptance criteria”.</p></div>
    <div className="requirements-grid">
      <div data-tour="requirements">
        <label htmlFor={id + 'prd'}>Your PRD</label>
        <textarea id={id + 'prd'} rows={13} value={props.prd}
          placeholder={'## Acceptance criteria\n- A customer who leaves the postcode empty is asked to enter it.'}
          onChange={event => props.onRequirements(event.target.value)}/>
      </div>
      <div className="requirements-side">
        <fieldset className="samples" disabled={props.busy}><legend>Start from a sample</legend>
          <button type="button" onClick={() => props.onSample('insurance')}>Home insurance quote</button>
          <button type="button" onClick={() => props.onSample('orders')}>Order cancellation</button>
        </fieldset>
        <label className="upload-area">Upload Markdown PRD
          <input type="file" accept=".md,.txt" onChange={event => {
            const file = event.target.files?.[0]; if (file) props.onFile(file);
          }}/>
        </label>
        <label htmlFor={id + 'context'}>Page paths and test IDs <span className="optional">(optional)</span></label>
        <textarea id={id + 'context'} rows={3} value={props.context} placeholder={'/quote.html\npostcode, get-quote, price'}
          onChange={event => props.onContext(event.target.value)}/>
        <button className="primary" disabled={props.busy || !props.prd.trim()} onClick={props.onDraft}>
          {props.busy ? 'Drafting…' : 'Draft plan'}</button>
        {props.publicDemo && <p className="field-hint">The samples come with steps. For your own PRD, this demo lists the
          requirements and you add the steps, because it does not call an AI service.</p>}
      </div>
    </div>
  </section>;
}
