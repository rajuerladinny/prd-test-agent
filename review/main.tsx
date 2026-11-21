import { useState } from 'react';
import { Workspace } from './workspace/Workspace';
import { createRoot } from 'react-dom/client';
import { RequirementsForm } from './components/RequirementsForm';
import { ScenarioEditor } from './components/ScenarioEditor';
import { useReviewPlan } from './useReviewPlan';
import './review.css';

function App() {
  const plan = useReviewPlan();
  const [tab,setTab] = useState('draft');
  return <main>
    <header>
      <h1>Feature test review</h1>
      <button disabled={plan.busy} onClick={() => void plan.load('demo')}>Load demo</button>
    </header>
    <nav aria-label="Review mode">
      <button aria-pressed={tab==='draft'} onClick={()=>setTab('draft')}>Quick draft</button>
      <button aria-pressed={tab==='saved'} onClick={()=>setTab('saved')}>Saved workspace</button>
    </nav>
    {tab==='saved' ? <Workspace/> : <>
    <RequirementsForm framework={plan.framework} prd={plan.prd} context={plan.context} busy={plan.busy}
      onFramework={plan.setFramework} onFile={file => void plan.load(file)} onRequirements={plan.changeRequirements}
      onContext={plan.changeContext} onDraft={() => void plan.load('draft')} />
    {plan.rows.length > 0 && <section aria-label="Scenario review">
      <h2>Review scenarios</h2>
      <p>{plan.rows.filter(row => row.approved).length} of {plan.rows.length} approved</p>
      {plan.rows.map((row, index) => <ScenarioEditor key={row.text} scenario={row}
        onEdit={source => plan.edit(index, source)} onApproval={checked => plan.approve(index, checked)} />)}
      <button className="primary" onClick={plan.save}>Download reviewed plan</button>
    </section>}
    <output role="status">{plan.notice}</output>
    </>}
  </main>;
}

createRoot(document.getElementById('root')!).render(<App />);

