import type { Framework } from '../types';

export interface Run {
  id: string;
  status: 'awaiting_approval' | 'approved' | 'rejected' | 'failed' | 'created' | 'analyzing';
  framework: Framework;
  repository: string | null;
  requirements: string[];
  error: string | null;
}
export interface Requirement {
  id: string;
  text: string;
  source_line: number;
  ambiguity_flags: string[];
}
export type Decision = 'pending' | 'approved' | 'rejected' | 'needs_clarification';
export interface RequirementReview { requirement_id: string; review_status: Decision }
export interface PlannedScenario {
  scenario_id: string;
  requirement_id: string;
  kind: string;
  requirement: string;
  objective: string;
  missing_information: string[];
}
export interface Snapshot {
  scenario_id: string;
  revision: string;
  preview_file: string;
  test_id: string;
  expected_text: string;
  interactions?: unknown[];
  framework: Framework;
}
export interface SavedApproval { scenario: Snapshot; approved_at: string }
export interface EvidenceReport {
  artifact_contents_verified: boolean;
  generated_test_execution_verified: boolean;
  verified_coverage_pct: number;
  workflow_run_id: number;
  artifact_id: number;
  archive_digest: string;
  framework: Framework;
  producer_reported_outcomes: Record<string, number>;
}
export interface SavedReport { scenario_id: string; revision: string; receipt: EvidenceReport; verified_at: string }
export interface RunDetail {
  run: Run;
  requirements: Requirement[];
  questions: string[];
  review: RequirementReview[];
  ready: boolean;
  scenarios: PlannedScenario[];
  approvals: SavedApproval[];
  reports: SavedReport[];
}
export interface WritebackBundle {
  run_id: string;
  repository: string;
  framework: string;
  head_branch: string;
  bundle_digest: string;
  files: {path: string; content: string}[];
  approved_requirements: number;
  approved_scenarios: number;
  verified_reports: number;
}
export interface WritebackRecord {
  bundle_digest: string;
  repository: string;
  base_branch: string;
  head_branch: string;
  status: 'approved' | 'creating' | 'opened' | 'failed';
  approved_at: string;
  pull_request_number: number | null;
  pull_request_url: string | null;
  error: string | null;
}
