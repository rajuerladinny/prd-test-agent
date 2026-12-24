import type {ReactNode} from 'react';
import {Replay} from './Replay';

const SOURCE = 'https://github.com/rajuerladinny/prd-test-agent';

const FLOW: {who: string; title: string; text: string; proof: ReactNode}[] = [
  {who: 'You', title: 'Add your PRD', text: 'Each bullet becomes one numbered requirement.',
    proof: <p className="proof-prd">Choosing a £500 excess lowers that price to £167.40.</p>},
  {who: 'Agent', title: 'Draft the steps', text: 'It suggests what to do and check. Without an AI key, you add the steps.',
    proof: <p>Choose <strong>£500</strong> in <code>excess</code></p>},
  {who: 'You', title: 'Approve each test', text: 'Read the exact steps first. Any edit clears the approval.',
    proof: <p className="proof-approved">Steps approved</p>},
  {who: 'GitHub', title: 'Run on pull requests', text: 'Only approved tests run, in Playwright, Cypress or Selenium.',
    proof: <p>PRD checks <strong className="proof-fail">failed</strong></p>},
  {who: 'You', title: 'Read the proof', text: 'See what passed, failed or needs review, with a screenshot of any failure.',
    proof: <p>Shown <strong className="proof-fail">£186.00</strong><br/>Expected <strong>£167.40</strong></p>},
];

const COMPARISON: [string, string, string][] = [
  ['Which requirements were tested?', 'You read the test code to work it out.', 'Every requirement is listed with its own result.'],
  ['Who agreed that the test is right?', 'It depends on who reviewed the code.', 'A person approves the exact steps before they can run.'],
  ['What if the test is wrong?', 'The agent may change a failing test until it passes.', 'Tests come only from the approved plan. The agent cannot approve its own changes.'],
  ['What if the PRD changes?', 'Old tests keep passing without a warning.', 'The run stops until someone reviews the new wording.'],
  ['What can you show a client or auditor?', 'Test code and a chat history.', 'A report that links each requirement to its evidence.'],
];

export function Overview({onStart}: {onStart: () => void}) {
  return <div className="overview">
    <div className="night"><header className="hero">
      <h1>Prove that every requirement was tested</h1>
      <p>PRD Test Agent turns your product requirements into browser tests that you approve. Then it shows
        which requirements work, which are broken and which nobody has checked.</p>
      <div className="hero-actions">
        <button className="primary large" onClick={onStart}>Try it with a sample PRD</button>
        <a className="text-link" href="#how-it-works">See how it works</a>
      </div>
    </header>
    <Replay/></div>

    <section className="plain" id="how-it-works" aria-labelledby="flow-title">
      <h2 id="flow-title">From PRD to proof in five steps</h2>
      <p className="lead">AI helps with the drafting. A person makes every decision that matters.</p>
      <ol className="flow">
        {FLOW.map(step => <li key={step.title} className={'flow-' + step.who.toLowerCase()}>
          <div className="flow-proof">{step.proof}</div>
          <span className="flow-who">{step.who}</span>
          <h3>{step.title}</h3>
          <p>{step.text}</p>
        </li>)}
      </ol>
    </section>

    <section className="plain" aria-labelledby="why-title">
      <h2 id="why-title">Why not just ask an AI agent to write the tests?</h2>
      <p className="lead">You can, and for a quick check you should. Use PRD Test Agent when someone will ask
        you to prove what was tested, such as a client, a bank or an insurer.</p>
      <table className="comparison">
        <thead><tr><th scope="col">The question</th><th scope="col">AI agent on its own</th><th scope="col">PRD Test Agent</th></tr></thead>
        <tbody>{COMPARISON.map(([question, alone, here]) => <tr key={question}>
          <th scope="row">{question}</th><td data-label="AI agent on its own">{alone}</td><td data-label="PRD Test Agent">{here}</td>
        </tr>)}</tbody>
      </table>
      <p className="together">They work well together: let your coding agent build the feature, and use this to check it against the PRD.</p>
    </section>

    <section className="closing" aria-labelledby="closing-title">
      <h2 id="closing-title">Try the review yourself</h2>
      <p>The sample PRD has 11 insurance requirements with steps already drafted. Approve one and download its test file.</p>
      <div className="hero-actions">
        <button className="primary large" onClick={onStart}>Open the sample PRD</button>
        <a className="text-link" href={SOURCE} target="_blank" rel="noreferrer">Read the code on GitHub</a>
      </div>
    </section>
  </div>;
}
