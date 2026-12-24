import '@fontsource-variable/geist/index.css';
import '@fontsource-variable/geist-mono/index.css';
import {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Workspace} from './workspace/Workspace';
import {Overview} from './overview/Overview';
import {RequirementsForm} from './components/RequirementsForm';
import {ScenarioReview} from './components/ScenarioReview';
import {RepositoryExport} from './components/RepositoryExport';
import {useReviewPlan} from './useReviewPlan';
import {startTour, type TourStep} from './tour';
import './review.css';

const SOURCE_URL = 'https://github.com/rajuerladinny/prd-test-agent';

const TOUR: TourStep[] = [
  {selectors: ['[data-tour="requirements"]'], title: 'Start with the requirements', text: 'Each bullet under “Acceptance criteria” becomes one requirement. Use a sample, or paste your own.'},
  {selectors: ['[data-tour="scenario"]'], title: 'Read what the test will do', text: 'These are the exact steps the browser will follow. You can edit, reorder or remove them.'},
  {selectors: ['[data-tour="approve"]'], title: 'Approve it', text: 'Only approved tests can run. If you edit a step later, you need to approve it again.'},
  {selectors: ['[data-tour="download"]'], title: 'Take the plan with you', text: 'Commit the approved plan next to your feature. The GitHub Action runs it on every pull request.'},
  {selectors: ['[data-tour="repository"]'], title: 'Or get ready-made test files', text: 'Download the approved tests as normal Playwright, Cypress or Selenium files.'},
];

type Tab = 'overview' | 'design' | 'saved';

function App() {
  const plan = useReviewPlan();
  // Coming back from GitHub's connect flow lands on the saved workspace.
  const [tab, setTab] = useState<Tab>(() => new URLSearchParams(window.location.search).has('github') ? 'saved' : 'overview');
  const [publicDemo, setPublicDemo] = useState(false);
  useEffect(() => {
    let live = true;
    fetch('/api/demo').then(response => response.ok ? response.json() : {public_demo: false})
      .then(info => { if (live && info.public_demo) setPublicDemo(true); }).catch(() => undefined);
    return () => { live = false; };
  }, []);

  function open(next: Tab) { setTab(next); window.scrollTo(0, 0); }
  function startSample() {
    if (!plan.rows.length && !plan.prd.trim()) void plan.load('insurance');
    open('design');
  }
  const approved = plan.rows.filter(row => row.approved).length;
  const reviewed = plan.rows.length > 0 && approved === plan.rows.length;
  const tabs: [Tab, string][] = [['overview', 'Overview'], ['design', 'Design tests'],
    ...(publicDemo ? [] : [['saved', 'Saved workspace'] as [Tab, string]])];

  return <>
    <header className={'site-header' + (tab === 'overview' ? ' on-night' : '')}>
      <button className="brand" onClick={() => open('overview')}>
        <img src="/favicon.svg" alt="" width={28} height={28}/>PRD Test Agent
      </button>
      <nav aria-label="Main">
        {tabs.map(([key, name]) => <button key={key} className="nav-item" aria-current={tab === key ? 'page' : undefined}
          onClick={() => open(key)}>{name}</button>)}
      </nav>
      <a className="source-link" href={SOURCE_URL} target="_blank" rel="noreferrer">GitHub</a>
    </header>
    <main>
      {tab === 'overview' && <Overview onStart={startSample}/>}
      {tab === 'saved' && !publicDemo && <>
        <header className="page-heading"><div><h1>Saved workspace</h1>
          <p>Resume a review, approve tests and check verified evidence.</p></div></header>
        <Workspace/>
      </>}
      {tab === 'design' && <>
        <header className="page-heading">
          <div><h1>Design tests</h1>
            <p>Turn requirements into tests you have approved. {publicDemo && 'Nothing you type in this demo is saved.'}</p></div>
          {plan.rows.length > 0 && <button onClick={() => startTour(TOUR)}>Take the tour</button>}
        </header>
        <nav className="stepper" aria-label="Progress"><ol>
          <li className={plan.rows.length ? 'done' : 'current'}><a href="#requirements"><strong>Requirements</strong>
            <span>{plan.rows.length ? plan.rows.length + ' found' : 'Add your PRD'}</span></a></li>
          <li className={reviewed ? 'done' : plan.rows.length ? 'current' : ''}><a href="#scenarios"><strong>Review</strong>
            <span>{plan.rows.length ? approved + ' of ' + plan.rows.length + ' approved' : 'Approve each test'}</span></a></li>
          <li className={reviewed ? 'current' : ''}><a href="#get-tests"><strong>Get the tests</strong>
            <span>{approved ? approved + ' ready' : 'Download or run them'}</span></a></li>
        </ol></nav>
        <RequirementsForm prd={plan.prd} context={plan.context} busy={plan.busy} publicDemo={publicDemo}
          onFile={file => void plan.load(file)} onSample={sample => void plan.load(sample)}
          onRequirements={plan.changeRequirements} onContext={plan.changeContext} onDraft={() => void plan.load('draft')}/>
        <output role="status" className={plan.notice ? 'notice-error' : ''}>{plan.notice}</output>
        <ScenarioReview rows={plan.rows} edit={plan.edit} approve={plan.approve}/>
        <RepositoryExport rows={plan.rows} framework={plan.framework} onFramework={plan.setFramework} onDownloadPlan={plan.save}/>
      </>}
    </main>
    <footer className="site-footer"><p>PRD Test Agent never runs a test, or writes to a repository, without a person’s approval.</p>
      <a href={SOURCE_URL + '/blob/main/SECURITY.md'} target="_blank" rel="noreferrer">Security guidelines</a></footer>
  </>;
}

createRoot(document.getElementById('root')!).render(<App/>);
