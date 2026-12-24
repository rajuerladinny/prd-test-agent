import type {Framework} from '../types';
import type {Run, RunDetail, Requirement, Decision, PlannedScenario, SavedApproval, SavedReport} from './types';
export const runStatusLabels: Record<Run['status'], string>;
export function filterRuns(runs: Run[], query?: string, framework?: Framework | 'all', status?: Run['status'] | 'all'): Run[];
export interface TraceabilityRow {
  requirement: Requirement;
  review: Decision;
  scenarios: PlannedScenario[];
  approvals: SavedApproval[];
  receipts: SavedReport[];
}
export function traceabilityRows(detail: RunDetail): TraceabilityRow[];
