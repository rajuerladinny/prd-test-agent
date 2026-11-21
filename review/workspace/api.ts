import { request } from '../api';
import type { Run, RunDetail, SavedApproval, SavedReport } from './types';

export async function api<T>(path: string, method = 'GET', body?: unknown, headers?: HeadersInit): Promise<T> {
  const response = await request('/api/' + path, {
    method, credentials: 'same-origin', cache: 'no-store',
    headers: {'Content-Type':'application/json', ...headers},
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  return response.json();
}

export async function runDetail(id: string): Promise<RunDetail> {
  const root = 'orchestration/runs/' + encodeURIComponent(id);
  const [run, checkpoint, review, approvals, reports] = await Promise.all([
    api<Run>(root),
    api<{analysis?: {requirements: RunDetail['requirements']; questions: string[]}}>(root + '/checkpoint'),
    api<{rows:RunDetail['review'];ready_for_generation:boolean}>(root + '/requirements/review'),
    api<SavedApproval[]>('workspace/runs/' + id + '/approvals'),
    api<SavedReport[]>('workspace/runs/' + id + '/reports')
  ]);
  const plan = review.ready_for_generation && ['approved','awaiting_approval'].includes(run.status)
    ? await api<{scenarios:RunDetail['scenarios']}>(root + '/scenarios/plan','POST')
    : {scenarios:[]};
  return {run,requirements:checkpoint.analysis?.requirements ?? [],questions:checkpoint.analysis?.questions ?? [],
    review:review.rows,ready:review.ready_for_generation,scenarios:plan.scenarios,approvals,reports};
}

export function downloadJson(filename: string, value: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));
  const link = document.createElement('a');
  link.href = url; link.download = filename; link.click();
  setTimeout(() => URL.revokeObjectURL(url),1000);
}
