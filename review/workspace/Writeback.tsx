import { useEffect, useState } from 'react';
import { api } from './api';
import type { RunDetail, WritebackBundle, WritebackRecord } from './types';

interface Props {
  detail: RunDetail;
  busy: boolean;
  perform: (action: () => Promise<void>) => Promise<void>;
}

/** Separate, digest-bound approval before a draft pull request is opened. Nothing is ever merged. */
export function Writeback({detail, busy, perform}: Props) {
  const root = 'orchestration/runs/' + detail.run.id + '/writeback';
  const [config, setConfig] = useState<{token_configured: boolean; allowlist_configured: boolean; github_app_enabled?: boolean}>();
  const [bundle, setBundle] = useState<WritebackBundle>();
  const [records, setRecords] = useState<WritebackRecord[]>([]);
  const [base, setBase] = useState('main');

  useEffect(() => {
    let live = true;
    void Promise.all([
      api<{token_configured: boolean; allowlist_configured: boolean; github_app_enabled?: boolean}>('orchestration/writeback/config'),
      api<WritebackRecord[]>(root)
    ]).then(([settings, saved]) => { if (live) { setConfig(settings); setRecords(saved); } }).catch(() => {});
    return () => { live = false; };
  }, [root]);

  const ready = Boolean((config?.token_configured && config.allowlist_configured) || config?.github_app_enabled);
  const current = bundle && records.find(record => record.bundle_digest === bundle.bundle_digest);

  return <section aria-labelledby="writeback-heading">
    <h2 id="writeback-heading">Publish to GitHub</h2>
    <p>Prepare a draft pull request in <code>{detail.run.repository}</code> with one {detail.run.framework} test file
      per approved scenario, plus the requirement review and verified evidence. You approve the exact files first.
      The pull request is always a draft and is never merged automatically.</p>
    {config && !ready && <p className="workspace-warning">GitHub is not connected on this server. Use Connect GitHub
      above, or an operator can set WRITEBACK_GITHUB_TOKEN and WRITEBACK_REPOSITORIES.</p>}
    <button disabled={busy} onClick={() => void perform(async () => {
      setBundle(await api<WritebackBundle>(root + '/preview'));
      setRecords(await api<WritebackRecord[]>(root));
    })}>Preview pull request files</button>

    {bundle && <>
      <p>Branch <code>{bundle.head_branch}</code> · digest <code>{bundle.bundle_digest.slice(0, 16)}…</code></p>
      <p>{bundle.approved_requirements} approved requirements · {bundle.approved_scenarios} approved scenarios ·{' '}
        {bundle.verified_reports} verified evidence receipts</p>
      {bundle.files.map(file => <details key={file.path}>
        <summary>{file.path}</summary><pre>{file.content}</pre>
      </details>)}

      {!current && <form onSubmit={event => {
        event.preventDefault();
        void perform(async () => {
          await api(root + '/approval', 'POST', {bundle_digest: bundle.bundle_digest, base_branch: base});
          setRecords(await api<WritebackRecord[]>(root));
        });
      }}>
        <fieldset disabled={busy}>
          <label>Base branch<input required maxLength={100} pattern="[A-Za-z0-9_][A-Za-z0-9._/\-]{0,99}"
            value={base} onChange={e => setBase(e.target.value)}/></label>
          <button className="primary">Approve these exact files</button>
        </fieldset>
      </form>}

      {current && current.status !== 'opened' && <>
        <p>Approved for <code>{current.base_branch}</code>.{current.error && <> Last attempt: {current.error}</>}</p>
        <button className="primary" disabled={busy || !ready} onClick={() => void perform(async () => {
          await api(root + '/pull-request', 'POST', {bundle_digest: bundle.bundle_digest});
          setRecords(await api<WritebackRecord[]>(root));
        })}>Open draft pull request</button>
      </>}
    </>}

    {records.length > 0 && <>
      <h3>Pull requests for this run</h3>
      <ul>{records.map(record => <li key={record.bundle_digest}>
        {record.status === 'opened' && record.pull_request_url
          ? <a href={record.pull_request_url} target="_blank" rel="noreferrer">
              Draft pull request #{record.pull_request_number}</a>
          : <span>{record.status === 'failed' ? 'Failed: ' + (record.error ?? '') : 'Approved, not opened yet'}</span>}
        {' '}· base <code>{record.base_branch}</code> · digest <code>{record.bundle_digest.slice(0, 12)}</code>
      </li>)}</ul>
    </>}
  </section>;
}
