import type {EditableStep} from '../steps';

export interface Shown {error?: string; outcome?: string; price?: string}

const CLAIMS: [string, string][] = [['claims-none', 'None'], ['claims-some', '1 or 2'], ['claims-many', '3 or more']];

/** A small copy of demo/quote.html, showing its state after the given steps. */
export function QuotePreview({steps, shown}: {steps: EditableStep[]; shown: Shown}) {
  const reloaded = steps.findLastIndex(step => step.action === 'reload');
  const live = steps.slice(reloaded + 1);
  const value = (target: string, start: string) => live.findLast(step => step.target === target)?.expected ?? start;
  const ticked = (target: string) => live.some(step => step.action === 'check' && step.target === target);
  const claims = CLAIMS.find(([id]) => ticked(id))?.[0] ?? 'claims-none';
  const last = steps.at(-1);
  const at = (target: string) => last?.target === target ? 'touched' : undefined;
  const quoted = live.some(step => step.action === 'click');
  return <div className="quote-preview" aria-hidden="true">
    <p className="quote-title">Home insurance quote</p>
    <dl>
      <div className={at('postcode')}><dt>Postcode</dt><dd>{value('postcode', '')}</dd></div>
      <div className={at('property-type')}><dt>Property type</dt><dd>{value('property-type', 'House')}</dd></div>
      <div className={at('bedrooms')}><dt>Bedrooms</dt><dd>{value('bedrooms', '1')}</dd></div>
      <div className={at('rebuild-cost')}><dt>Rebuild cost (£)</dt><dd>{value('rebuild-cost', '')}</dd></div>
      <div className={'wide ' + (last?.target.startsWith('claims-') ? 'touched' : '')}><dt>Claims in the last 5 years</dt>
        <dd className="choices">{CLAIMS.map(([id, name]) => <span key={id} className={id === claims ? 'chosen' : ''}>{name}</span>)}</dd></div>
      <div className={at('excess')}><dt>Voluntary excess</dt><dd>{value('excess', '£250')}</dd></div>
      <div className={'confirm ' + (at('confirm') ?? '')}><dt>Details confirmed</dt><dd>{ticked('confirm') ? 'Yes' : 'No'}</dd></div>
    </dl>
    <p className={'quote-button ' + (at('get-quote') ?? '')}>Get my quote</p>
    <div className="quote-result">{quoted && <><span>{shown.error ?? shown.outcome}</span>{shown.price && <strong>{shown.price}</strong>}</>}</div>
  </div>;
}
