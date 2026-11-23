import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Workspace } from './workspace/Workspace';
import { RequirementsForm } from './components/RequirementsForm';
import { ScenarioReview } from './components/ScenarioReview';
import { SampleReport } from './components/SampleReport';
import { RepositoryExport } from './components/RepositoryExport';
import { useReviewPlan } from './useReviewPlan';
import { startTour, tourSeen, type TourStep } from './tour';
import './review.css';

const SOURCE_URL='https://github.com/rajuerladinny/prd-test-agent';

const TOUR: TourStep[] = [
  { title: 'Welcome to the PRD Test Agent 👋', text: 'It turns a product requirements document (PRD) into browser tests. A person reviews and approves every test before anything runs. This short tour shows you how.' },
  { selectors: ['[data-tour="requirements"]'], title: '1. Start from the requirements', text: 'The sample PRD is loaded: an order-cancellation feature with two acceptance criteria. Upload your own Markdown PRD here, or edit this one.' },
  { selectors: ['[data-tour="framework"]'], title: '2. Choose the test framework', text: 'The same reviewed plan can run in Playwright, Cypress or Selenium.' },
  { selectors: ['[data-tour="scenario"]'], title: '3. Review each scenario', text: 'Select a requirement to review its scenario. Add, edit and reorder actions with the visual step editor. Advanced JSON is available when you need it.' },
  { selectors: ['[data-tour="approve"]'], title: '4. Approve before anything runs', text: 'Nothing executes until a person ticks Approve. Invalid steps are rejected, so a bad draft can\'t slip through.' },
  { selectors: ['[data-tour="download"]'], title: '5. Download the reviewed plan', text: 'The approved plan is committed with the feature and run in CI, for example as a GitHub Actions check on every pull request.' },
  { selectors: ['[data-tour="report"]'], title: '6. See the test report', text: 'Real recorded runs of this plan: one where the feature works, and one where a regression is caught, with the failing check and a screenshot.' },
];

function App() {
  const plan=useReviewPlan();
  // Coming back from GitHub's connect flow lands on the saved workspace.
  const [tab,setTab]=useState(()=>new URLSearchParams(window.location.search).has('github')?'saved':'draft');
  const [publicDemo,setPublicDemo]=useState(false);
  useEffect(()=>{
    let live=true;
    fetch('/api/demo').then(response=>response.ok?response.json():{public_demo:false}).then(info=>{
      if(live&&info.public_demo){setPublicDemo(true);void plan.load('demo');}
    }).catch(()=>undefined);
    return ()=>{live=false;};
  },[]);
  useEffect(()=>{
    if(publicDemo&&plan.rows.length&&!tourSeen('prd-demo')){
      const timer=setTimeout(()=>startTour('prd-demo',TOUR),900);
      return ()=>clearTimeout(timer);
    }
  },[publicDemo,plan.rows.length]);
  const approved=plan.rows.filter(row=>row.approved).length;
  const ready=plan.rows.length>0&&approved===plan.rows.length;
  return <div className="app-shell">
    <aside className="sidebar" aria-label="Workspace navigation">
      <a className="brand" href="#designer" onClick={()=>setTab('draft')}>
        <span className="brand-mark" aria-hidden="true">✓</span><span>PRD Test Agent<small>Test workspace</small></span>
      </a>
      <div className="sidebar-group">
        <span className="nav-label">WORKSPACE</span>
        <button className={tab==='draft'?'nav-item active':'nav-item'} onClick={()=>setTab('draft')}><span aria-hidden="true">◫</span>Test design</button>
        {!publicDemo&&<button className={tab==='saved'?'nav-item active':'nav-item'} onClick={()=>setTab('saved')}><span aria-hidden="true">▤</span>Saved workspace</button>}
        {publicDemo&&<a className="nav-item" href="#recorded-runs" onClick={()=>setTab('draft')}><span aria-hidden="true">◷</span>Recorded runs</a>}
      </div>
      <div className="sidebar-note">
        <strong>{publicDemo?'Public demo':'Review before execution'}</strong>
        <p>{publicDemo?'Explore sample requirements and recorded results.':'Review the exact steps and assertions before approving a test.'}</p>
        {publicDemo&&<button className="text-button" onClick={()=>startTour('prd-demo',TOUR)}>Take the tour ↗</button>}
      </div>
      <div className="sidebar-footer">Review · Approve · Export · <a href={SOURCE_URL} target="_blank" rel="noreferrer">GitHub</a></div>
    </aside>
    <div className="app-content">
      <div className="topbar"><span>Workspace <span aria-hidden="true">/</span> {tab==='draft'?'Test design':'Saved runs'}</span>
        <span className="topbar-actions">
          <a className="source-link" href={SOURCE_URL} target="_blank" rel="noreferrer">GitHub <span aria-hidden="true">↗</span></a>
          <span className="environment-label"><i aria-hidden="true"/>{publicDemo?'Public demo':'Review workspace'}</span>
        </span>
      </div>
      <main id="designer">
        <header className="page-heading">
          <div><p className="eyebrow">PRD TEST AGENT</p><h1>{tab==='draft'?'Design tests with confidence.':'Your saved test workspace.'}</h1>
            <p className="page-description">{tab==='draft'?'Turn acceptance criteria into a reviewed automation plan.':'Resume reviews, approve scenarios and inspect verified evidence.'}</p>
          </div>
          {tab==='draft'&&<button className="secondary" disabled={plan.busy} onClick={()=>void plan.load('demo')}>Load demo <span aria-hidden="true">↗</span></button>}
        </header>
        {publicDemo&&<div className="demo-notice" role="note"><span className="status neutral">Demo mode</span>
          <span>Sample PRD and recorded results. Your inputs stay in this session. Paste your GitHub repository below
            to download the approved scenarios as test files for it.</span>
          <button className="text-button" onClick={()=>startTour('prd-demo',TOUR)}>Take the tour</button>
          <a className="text-button" href={SOURCE_URL} target="_blank" rel="noreferrer">Source code on GitHub ↗</a>
        </div>}
        {tab==='saved'&&!publicDemo?<Workspace/>:<>
          <div className="design-overview" aria-label="Review progress">
            <div><span className="overview-label">Requirements</span><strong>{plan.rows.length}</strong><small>Drafted scenarios</small></div>
            <div><span className="overview-label">Approved</span><strong>{approved}<span> / {plan.rows.length}</span></strong><small>Human reviewed</small></div>
            <div><span className="overview-label">Plan status</span><strong className="overview-state">{ready?'Ready to export':plan.rows.length?'Awaiting review':'Add requirements'}</strong><small>{ready?'All scenarios approved':'Approval required before execution'}</small></div>
          </div>
          <nav className="workflow-nav" aria-label="Design workflow">
            <a href="#requirements" className="workflow-current">Requirements <span>↓</span></a>
            <a href="#scenarios">Review scenarios <span>↓</span></a>
            <a href="#scenarios">Export plan <span>↗</span></a>
            <a href="#repository-export">Your repository <span>↓</span></a>
          </nav>
          <div className="designer-grid">
            <div id="requirements">
              <RequirementsForm framework={plan.framework} prd={plan.prd} context={plan.context} busy={plan.busy}
                onFramework={plan.setFramework} onFile={file=>void plan.load(file)}
                onRequirements={plan.changeRequirements} onContext={plan.changeContext} onDraft={()=>void plan.load('draft')}/>
            </div>
            <ScenarioReview rows={plan.rows} edit={plan.edit} approve={plan.approve} download={plan.save}/>
          </div>
          <RepositoryExport rows={plan.rows} framework={plan.framework} onFramework={plan.setFramework}/>
          <output role="status" className={plan.notice?'notice-error':''}>{plan.notice}</output>
          {publicDemo&&<div id="recorded-runs"><SampleReport/></div>}
        </>}
      </main>
    </div>
  </div>;
}

createRoot(document.getElementById('root')!).render(<App/>);
