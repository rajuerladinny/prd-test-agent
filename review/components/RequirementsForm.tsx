import {useId} from 'react';
import type {Framework} from '../types';
import {FrameworkSelect} from './FrameworkSelect';

interface Props {
  framework:Framework;
  prd:string;
  context:string;
  busy:boolean;
  onFramework:(framework:Framework)=>void;
  onFile:(file:File)=>void;
  onRequirements:(value:string)=>void;
  onContext:(value:string)=>void;
  onDraft:()=>void;
}
export function RequirementsForm(props:Props) {
  const id=useId();
  return <section className="requirements-panel" aria-label="Plan inputs">
    <div className="panel-heading"><div><h2>Requirements</h2><p>Define what this feature should do.</p></div></div>
    <div className="requirements-body">
      <FrameworkSelect value={props.framework} onChange={props.onFramework}/>
      <label className="upload-area">Upload Markdown PRD
        <span>Choose a .md or .txt document</span>
        <input type="file" accept=".md,.txt" onChange={event=>{
          const file=event.target.files?.[0];if(file)props.onFile(file);
        }}/>
      </label>
      <div data-tour="requirements">
        <label htmlFor={id+'prd'}>Acceptance criteria</label>
        <textarea id={id+'prd'} rows={9} value={props.prd}
          placeholder={'## Acceptance criteria\n- Describe the expected behavior.'}
          onChange={event=>props.onRequirements(event.target.value)}/>
      </div>
      <label htmlFor={id+'context'}>Feature paths and test IDs</label>
      <textarea id={id+'context'} rows={3} value={props.context} placeholder="Routes and stable test IDs for this feature"
        onChange={event=>props.onContext(event.target.value)}/>
      <button className="primary full-width" disabled={props.busy||!props.prd.trim()} onClick={props.onDraft}>
        {props.busy?'Drafting…':'Draft plan'} <span aria-hidden="true">→</span>
      </button>
    </div>
  </section>;
}
