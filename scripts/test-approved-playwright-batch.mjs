import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import assert from 'node:assert/strict';

const dir = mkdtempSync(join(tmpdir(), 'approved-batch-negative-'));
const runId = '32b825b4-49b7-43fe-bc6a-5542bc15f4e5';
const sha = 'a'.repeat(40);
const scenario = id => ({
  scenario_id: id, requirement_id: 'REQ-001', run_id: runId,
  revision: sha, repository: 'example/repo', framework: 'playwright',
  preview_file: 'demo/index.html', test_id: 'status', expected_text: 'Pending'
});
const execute = (name, contract, expected) => {
  const file = join(dir, name + '.json');
  writeFileSync(file, JSON.stringify(contract));
  const result = spawnSync(process.execPath, ['scripts/approved-playwright-batch.mjs', file], {
    encoding: 'utf8', env: { ...process.env, GITHUB_SHA: sha, GITHUB_REPOSITORY: 'example/repo' }
  });
  assert.notEqual(result.status, 0, name + ' must be rejected');
  assert.match(result.stderr + result.stdout, expected, name);
};
try {
  const one = scenario('REQ-001-POSITIVE');
  execute('empty', { scenarios: [], artifact_prefix: '' }, /Invalid approved scenario batch/);
  execute('duplicate', { scenarios: [one, one], artifact_prefix: '' }, /Invalid approved scenario batch/);
  execute('oversized', { scenarios: Array.from({length:11}, (_, i) => scenario('REQ-' + String(i+1).padStart(3,'0') + '-POSITIVE')), artifact_prefix: '' }, /Invalid approved scenario batch/);
  execute('tampered', { scenarios: [one], artifact_prefix: 'prd-results-' + runId + '-playwright-' + '0'.repeat(64) }, /Approved batch evidence digest mismatch/);
  console.log('Batch negative contract tests passed');
} finally { rmSync(dir, {recursive:true,force:true}); }
