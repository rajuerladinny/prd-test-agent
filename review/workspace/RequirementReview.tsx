import { useId, useState } from 'react';
import type { Decision, RunDetail } from './types';

interface Props {
  detail: RunDetail;
  busy: boolean;
  save: (decisions: {requirement_id:string; decision:string; reason?:string}[]) => void;
  approve: () => void;
}
export function RequirementReview({detail,busy,save,approve}: Props) {
  const formId = useId();
  const [decisions,setDecisions] = useState<Record<string,Decision>>(
    Object.fromEntries(detail.review.map(row => [row.requirement_id,row.review_status])));
  const [reasons,setReasons] = useState<Record<string,string>>({});
  return <section aria-labelledby="requirements-heading">
    <h2 id="requirements-heading">Review requirements</h2>
    {detail.questions.map(question => <p key={question} className="workspace-warning">{question}</p>)}
    <form onSubmit={event => {
      event.preventDefault();
      save(detail.requirements.flatMap(row => {
        const decision = decisions[row.id] ?? 'pending';
        return decision === 'pending' ? [] : [{requirement_id:row.id,decision,
          ...(decision === 'approved' ? {} : {reason:reasons[row.id]})}];
      }));
    }}>
      <fieldset disabled={busy || detail.run.status !== 'awaiting_approval'}>
        {detail.requirements.map(row => <article key={row.id}>
          <h3>{row.id} · {row.text}</h3><p>PRD line {row.source_line}</p>
          <label htmlFor={formId+row.id}>Decision for {row.id}</label>
            <select id={formId+row.id} value={decisions[row.id] ?? 'pending'} onChange={e => setDecisions({...decisions,[row.id]:e.target.value as Decision})}>
              <option value="pending" disabled>Choose a decision</option>
              <option value="approved">Approve</option><option value="needs_clarification">Needs clarification</option>
              <option value="rejected">Reject</option>
            </select>
          {['needs_clarification','rejected'].includes(decisions[row.id]) &&
            <label>Reason for {row.id}<input required maxLength={1000} value={reasons[row.id] ?? ''}
              onChange={e => setReasons({...reasons,[row.id]:e.target.value})}/></label>}
        </article>)}
        <button type="submit">Save requirement review</button>
      </fieldset>
    </form>
    {detail.run.status === 'awaiting_approval' && <button className="primary" disabled={busy || !detail.ready}
      onClick={approve}>Approve run and lock requirement review</button>}
  </section>;
}
