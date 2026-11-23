import { useMemo, useState } from 'react';
import { buildFiles, zip } from '../../scripts/specs.mjs';
import { request } from '../api';
import type { Editor, Framework } from '../types';
import { parseRepository } from '../workspace/repository';

interface Preview {
  repository: string;
  url: string;
  description: string | null;
  default_branch: string;
  detected_frameworks: Framework[];
  folders: Record<Framework, string>;
}

interface Props {
  rows: Editor[];
  framework: Framework;
  onFramework: (framework: Framework) => void;
}

const NAMES: Record<Framework, string> = {playwright: 'Playwright', cypress: 'Cypress', selenium: 'Selenium'};
const DEFAULT_FOLDERS: Record<Framework, string> = {
  playwright: 'tests/prd-test-agent', cypress: 'cypress/e2e/prd-test-agent', selenium: 'tests/prd-test-agent'};

/** Paste a public GitHub repository and download the approved scenarios as test files for it. */
export function RepositoryExport({rows, framework, onFramework}: Props) {
  const [link, setLink] = useState('');
  const [preview, setPreview] = useState<Preview>();
  const [problem, setProblem] = useState('');
  const [checking, setChecking] = useState(false);
  const [open, setOpen] = useState('');

  const folder = preview?.folders[framework] ?? DEFAULT_FOLDERS[framework];
  const approved = rows.filter(row => row.approved).length;
  const built = useMemo(() => {
    try { return {files: buildFiles(framework, rows, folder, preview?.repository ?? ''), error: ''}; }
    catch (error) { return {files: [], error: error instanceof Error ? error.message : 'Check the approved steps.'}; }
  }, [rows, framework, folder, preview]);
  const tests = built.files.filter(file => !file.path.endsWith('README.md'));

  async function check() {
    setProblem(''); setChecking(true); setPreview(undefined);
    try {
      const repository = parseRepository(link);
      const response = await request('/api/repository/preview', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({repository})});
      setPreview(await response.json());
    } catch (error) {
      setProblem(error instanceof Error ? error.message : 'Could not read that repository.');
    } finally {
      setChecking(false);
    }
  }

  function download() {
    const name = (preview?.repository.split('/')[1] ?? 'prd') + '-acceptance-tests.zip';
    const url = URL.createObjectURL(new Blob([zip(built.files) as BlobPart], {type: 'application/zip'}));
    const anchor = document.createElement('a');
    anchor.href = url; anchor.download = name; anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const suggestion = preview && preview.detected_frameworks.length > 0 && !preview.detected_frameworks.includes(framework)
    ? preview.detected_frameworks[0] : undefined;

  return <section id="repository-export" className="repository-panel" aria-labelledby="repository-heading" data-tour="repository">
    <div className="panel-heading"><div>
      <h2 id="repository-heading">Test files for your repository</h2>
      <p>Paste your GitHub repository and get the approved scenarios as ready-to-run {NAMES[framework]} tests,
        placed where your tests live.</p>
    </div></div>
    <form className="repository-form" onSubmit={event => { event.preventDefault(); void check(); }}>
      <label htmlFor="repository-link">GitHub repository</label>
      <div className="repository-row">
        <input id="repository-link" value={link} onChange={event => { setLink(event.target.value); setProblem(''); }}
          placeholder="https://github.com/owner/repo" autoComplete="off" inputMode="url"/>
        <button type="submit" className="secondary" disabled={checking || !link.trim()}>{checking ? 'Checking…' : 'Check'}</button>
      </div>
      <p className="field-hint">Public repositories only. Nothing is written to GitHub and nothing is stored.</p>
    </form>
    {problem && <p role="alert" className="notice-error">{problem}</p>}
    {preview && <div className="repository-card" role="status">
      <p><a href={preview.url} target="_blank" rel="noreferrer"><strong>{preview.repository}</strong> ↗</a>
        <span className="muted"> · default branch <code>{preview.default_branch}</code></span></p>
      {preview.description && <p className="muted">{preview.description}</p>}
      <p>{preview.detected_frameworks.length
        ? <>Found {preview.detected_frameworks.map(f => NAMES[f]).join(' and ')} in <code>package.json</code>.</>
        : <>No test framework found in <code>package.json</code>; the files work once you add one.</>}
        {' '}Files go in <code>{folder}/</code>.</p>
      {suggestion && <button type="button" className="text-button" onClick={() => onFramework(suggestion)}>
        Use {NAMES[suggestion]} instead, to match this repository</button>}
    </div>}

    {approved === 0 ? <p className="empty-inline">Approve at least one scenario above to build test files.</p> : <>
      {built.error ? <p role="alert" className="notice-error">{built.error}</p> : <>
        <ul className="file-list">{built.files.map(file => <li key={file.path}>
          <button type="button" className="file-button" aria-expanded={open === file.path}
            onClick={() => setOpen(open === file.path ? '' : file.path)}><code>{file.path}</code></button>
          {open === file.path && <pre className="file-preview"><code>{file.content}</code></pre>}
        </li>)}</ul>
        <div className="repository-actions">
          <button type="button" className="primary" onClick={download}>
            Download {tests.length} test file{tests.length === 1 ? '' : 's'} (.zip)</button>
          <span className="muted">Copy the folder into {preview ? <code>{preview.repository}</code> : 'your repository'} and
            set the base URL to where your app runs.</span>
        </div>
      </>}
    </>}
    <p className="repository-note">In your own deployment, <strong>Connect GitHub</strong> opens these files as a draft
      pull request in your repository instead, including private repositories.</p>
  </section>;
}
