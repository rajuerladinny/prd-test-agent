import { useEffect, useState } from 'react';
import { api } from './api';

interface Installation {
  installation_id: number;
  account: string;
  account_type: string;
  connected_by: string;
  connected_at: string;
  manage_url: string;
  repositories: string[];
  error: string | null;
}

interface Status {
  enabled: boolean;
  configured: boolean;
  missing: string[];
  installations: Installation[];
}

interface Props {
  busy: boolean;
  perform: (action: () => Promise<void>) => Promise<void>;
  /** Connected repositories, offered as suggestions in the repository field. */
  onRepositories: (names: string[]) => void;
}

const RETURN_MESSAGES: Record<string, string> = {
  connected: 'GitHub is connected. Pick one of your repositories when you start a run.',
  requested: 'GitHub asked an organisation owner to approve the app. Connect again once they have.',
  state: 'That GitHub connection link was not valid or had expired. Start again with Connect GitHub.',
  denied: 'GitHub authorization was cancelled, so nothing was connected.',
  not_yours: 'Your GitHub account cannot access that installation, so it was not connected.',
  github: 'GitHub did not confirm the connection. Try again.',
  network: 'GitHub could not be reached. Try again.',
};

let cached: {text: string; ok: boolean} | null | undefined;

/** The ?github=… result of GitHub's redirect back to this page, read once and then removed from the URL. */
export function returnMessage(): {text: string; ok: boolean} | undefined {
  if (cached === undefined) cached = takeReturnMessage() ?? null;
  return cached ?? undefined;
}

function takeReturnMessage(): {text: string; ok: boolean} | undefined {
  const params = new URLSearchParams(window.location.search);
  const status = params.get('github');
  if (!status) return undefined;
  params.delete('github');
  const reason = params.get('reason') ?? '';
  params.delete('reason');
  const rest = params.toString();
  window.history.replaceState(null, '', window.location.pathname + (rest ? '?' + rest : '') + window.location.hash);
  if (status === 'connected') return {text: RETURN_MESSAGES.connected, ok: true};
  if (status === 'requested') return {text: RETURN_MESSAGES.requested, ok: true};
  return {text: RETURN_MESSAGES[reason] ?? RETURN_MESSAGES.github, ok: false};
}

/** Connect the team's GitHub repositories through the GitHub App. No personal tokens are pasted anywhere. */
export function GitHubConnect({busy, perform, onRepositories}: Props) {
  const [status, setStatus] = useState<Status>();
  const [message] = useState(returnMessage);

  async function load() {
    const next = await api<Status>('orchestration/github/status');
    setStatus(next);
    onRepositories(next.installations.flatMap(item => item.repositories));
  }

  useEffect(() => {
    void load().catch(() => setStatus({enabled: false, configured: false, missing: [], installations: []}));
  }, []);

  if (!status?.enabled) return message ? <p role="status">{message.text}</p> : null;
  return <section aria-labelledby="github-heading" className="github-connect">
    <h2 id="github-heading">Connect GitHub</h2>
    <p>Give PRD Test Agent access to the repositories you choose. When you approve a run, it adds the test cases to
      that repository as a draft pull request. You pick the repositories on GitHub, and you can remove access there
      at any time.</p>
    {message && <p role={message.ok ? 'status' : 'alert'} className={message.ok ? 'github-ok' : 'workspace-warning'}>
      {message.text}</p>}
    {!status.configured && <p className="workspace-warning">Connect GitHub is switched on but not finished on this
      server. Missing: {status.missing.join(', ')}. See docs/M17_CONNECT_GITHUB.md.</p>}
    {status.installations.map(item => <div key={item.installation_id} className="github-installation">
      <p><strong>{item.account}</strong> <span className="muted">({item.account_type === 'Organization' ?
        'organisation' : 'personal'} · connected by {item.connected_by})</span></p>
      {item.error ? <p className="workspace-warning">{item.error}</p> :
        item.repositories.length === 0 ? <p>No repositories selected yet.</p> :
          <ul className="github-repos">{item.repositories.map(name => <li key={name}><code>{name}</code></li>)}</ul>}
      <p className="github-actions">
        <a href={item.manage_url} target="_blank" rel="noreferrer">Choose repositories on GitHub ↗</a>
        <button type="button" className="text-button" disabled={busy} onClick={() => void perform(async () => {
          await api('orchestration/github/installations/' + item.installation_id + '/disconnect', 'POST')
            .catch(error => { if (!(error instanceof SyntaxError)) throw error; });  // 204 has no body
          await load();
        })}>Disconnect</button>
      </p>
    </div>)}
    {status.configured && <button type="button" className="primary" disabled={busy}
      onClick={() => void perform(async () => {
        const {url} = await api<{url: string}>('orchestration/github/connect', 'POST');
        window.location.assign(url);
      })}>{status.installations.length ? 'Connect another account' : 'Connect GitHub'}</button>}
  </section>;
}
