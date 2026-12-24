import {useId,useState} from 'react';
import {actionNames,readSteps,valueLabels,writeSteps} from '../steps';
import type {EditableStep,StepAction,StepFormat} from '../steps';

interface Props {
  source:string;
  onChange:(source:string)=>void;
  format?:StepFormat;
  label?:string;
}
export function StepBuilder({source,onChange,format='draft',label='Test steps'}:Props) {
  const id=useId();
  const [advanced,setAdvanced]=useState(false);
  const rows=readSteps(source,format);
  const actions=Object.keys(actionNames).filter(action=>format==='draft'||['click','reload','text'].includes(action)) as StepAction[];
  function change(index:number,updates:Partial<EditableStep>) {
    if(rows) onChange(writeSteps(rows.map((row,i)=>i===index?{...row,...updates}:row),format));
  }
  function move(index:number,delta:number) {
    if(!rows) return;
    const next=[...rows];
    [next[index],next[index+delta]]=[next[index+delta],next[index]];
    onChange(writeSteps(next,format));
  }
  return <div className="step-builder">
    <div className="subheading"><span>{label}</span>
      <button type="button" className="text-button" aria-pressed={advanced}
        onClick={()=>setAdvanced(value=>!value)}>{advanced?'Visual editor':'Advanced JSON'}</button>
    </div>
    {advanced||rows===null ? <>
      {rows===null&&<p className="field-help">This draft needs attention in the JSON editor before visual editing is available.</p>}
      <label htmlFor={id+'json'} className="sr-only">{label}</label>
      <textarea id={id+'json'} className="code-editor" rows={7} value={source} onChange={event=>onChange(event.target.value)}/>
    </> : <>
      {rows.length===0&&<div className="empty-inline">Add the actions and checks this scenario needs.</div>}
      <ol className="step-list">
        {rows.map((row,index)=><li key={index} className="step-row">
          <div className="step-title">
            <label htmlFor={id+'action'+index} className="sr-only">Action for step {index+1}</label>
            <select id={id+'action'+index} value={row.action} onChange={event=>change(index,{action:event.target.value as StepAction})}>
              {actions.map(action=><option key={action} value={action}>{actionNames[action]}</option>)}
            </select>
            <div className="step-tools">
              <button type="button" aria-label={'Move step '+(index+1)+' up'} disabled={index===0} onClick={()=>move(index,-1)}>↑</button>
              <button type="button" aria-label={'Move step '+(index+1)+' down'} disabled={index===rows.length-1} onClick={()=>move(index,1)}>↓</button>
              <button type="button" aria-label={'Remove step '+(index+1)} onClick={()=>onChange(writeSteps(rows.filter((_,i)=>i!==index),format))}>×</button>
            </div>
          </div>
          {row.action!=='reload'&&<label className="step-input">{row.action==='open'?'Page path':'Test ID'}
            <input aria-label={'Target for step '+(index+1)} value={row.target} placeholder={row.action==='open'?'/orders':'cancel-button'}
              onChange={event=>change(index,{target:event.target.value})}/>
          </label>}
          {valueLabels[row.action]&&<label className="step-input">{valueLabels[row.action]}
            <input aria-label={valueLabels[row.action]+' for step '+(index+1)} value={row.expected}
              onChange={event=>change(index,{expected:event.target.value})}/>
          </label>}
        </li>)}
      </ol>
      <button type="button" className="add-step" onClick={()=>onChange(writeSteps([...rows,{action:'click',target:'',expected:''}],format))}>+ Add step</button>
    </>}
  </div>;
}
