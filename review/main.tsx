import { useEffect, useState } from 'react';
import { Workspace } from './workspace/Workspace';
import { createRoot } from 'react-dom/client';
import { RequirementsForm } from './components/RequirementsForm';
import { ScenarioEditor } from './components/ScenarioEditor';
import { SampleReport } from './components/SampleReport';
import { useReviewPlan } from './useReviewPlan';
import { startTour, tourSeen, type TourStep } from './tour';
import './review.css';

const TOUR: TourStep[] = [
  { title: 'Welcome to the PRD Test Agent 👋', text: 'It turns a product requirements document (PRD) into browser tests. A person reviews and approves every test before anything runs. This short tour shows you how.' },
  { selectors: ['[data-tour="requirements"]'], title: '1. Start from the requirements', text: 'The sample PRD is loaded: an order-cancellation feature with two acceptance criteria. Upload your own Markdown PRD here, or edit this one.' },
  { selectors: ['[data-tour="framework"]'], title: '2. Choose the test framework', text: 'The same reviewed plan can run in Playwright, Cypress or Selenium.' },
  { selectors: ['[data-tour="scenario"]'], title: '3. Review each scenario', text: 'Every acceptance criterion becomes a scenario with editable test steps: open a page, click, reload, check the text. With an AI key configured, the steps are drafted for you.' },
  { selectors: ['[data-tour="approve"]'], title: '4. Approve before anything runs', text: 'Nothing executes until a person ticks Approve. Invalid steps are rejected, so a bad draft can\'t slip through.' },
  { selectors: ['[data-tour="download"]'], title: '5. Download the reviewed plan', text: 'The approved plan is committed with the feature and run in CI, for example as a GitHub Actions check on every pull request.' },
  { selectors: ['[data-tour="report"]'], title: '6. See the test report', text: 'Real recorded runs of this plan: one where the feature works, and one where a regression is caught, with the failing check and a screenshot.' },
];

function App() {
  const plan = useReviewPlan();
  const [tab,setTab] = useState('draft');
  const [publicDemo, setPublicDemo] = useState(false);
  useEffect(() => {
    fetch('/api/demo').then(r => r.ok ? r.json() : {public_demo: false}).then(info => {
      if (!info.public_demo) return;
      setPublicDemo(true);
      void plan.load('demo');
    }).catch(() => undefined);
    // Runs once on start; plan.load is stable enough for this one-time demo bootstrap.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    if (publicDemo && plan.rows.length && !tourSeen('prd-demo')) {
      const timer = setTimeout(() => startTour('prd-demo', TOUR), 900);
      return () => clearTimeout(timer);
    }
  }, [publicDemo, plan.rows.length]);
  return <>
    {publicDemo && <div className="demo-bar" role="note">
      <span><b>Live demo</b><span className="long"> · sample PRD and recorded results · nothing you enter is stored or sent to an AI service</span></span>
      <button type="button" onClick={() => startTour('prd-demo', TOUR)}>Take the tour</button>
    </div>}
    <main>
    <header>
      <h1>Feature test review</h1>
      <button disabled={plan.busy} onClick={() => void plan.load('demo')}>Load demo</button>
    </header>
    {!publicDemo && <nav aria-label="Review mode">
      <button aria-pressed={tab==='draft'} onClick={()=>setTab('draft')}>Quick draft</button>
      <button aria-pressed={tab==='saved'} onClick={()=>setTab('saved')}>Saved workspace</button>
    </nav>}
    {tab==='saved' && !publicDemo ? <Workspace/> : <>
    <RequirementsForm framework={plan.framework} prd={plan.prd} context={plan.context} busy={plan.busy}
      onFramework={plan.setFramework} onFile={file => void plan.load(file)} onRequirements={plan.changeRequirements}
      onContext={plan.changeContext} onDraft={() => void plan.load('draft')} />
    {plan.rows.length > 0 && <section aria-label="Scenario review">
      <h2>Review scenarios</h2>
      <p>{plan.rows.filter(row => row.approved).length} of {plan.rows.length} approved</p>
      {plan.rows.map((row, index) => <ScenarioEditor key={row.text} scenario={row} first={index === 0}
        onEdit={source => plan.edit(index, source)} onApproval={checked => plan.approve(index, checked)} />)}
      <button className="primary" data-tour="download" onClick={plan.save}>Download reviewed plan</button>
    </section>}
    <output role="status">{plan.notice}</output>
    {publicDemo && <SampleReport />}
    </>}
    </main>
  </>;
}

createRoot(document.getElementById('root')!).render(<App />);
