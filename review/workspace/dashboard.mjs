// Read-only projections of authenticated workspace responses.
export const runStatusLabels = {
  awaiting_approval: 'Awaiting approval', approved: 'Approved for execution',
  rejected: 'Rejected', failed: 'Analysis failed', created: 'Created', analyzing: 'Analyzing'
};

export function filterRuns(runs, query = '', framework = 'all', status = 'all') {
  const term = query.trim().toLowerCase();
  return runs.filter(run =>
    (!term || [run.id, run.repository ?? ''].some(value => value.toLowerCase().includes(term))) &&
    (framework === 'all' || run.framework === framework) &&
    (status === 'all' || run.status === status));
}

export function traceabilityRows(detail) {
  return detail.requirements.map(requirement => {
    const scenarios = detail.scenarios.filter(scenario => scenario.requirement_id === requirement.id);
    const ids = new Set(scenarios.map(scenario => scenario.scenario_id));
    const approvals = detail.approvals.filter(({scenario}) =>
      ids.has(scenario.scenario_id) && scenario.framework === detail.run.framework);
    const approvedKeys = new Set(approvals.map(({scenario}) => JSON.stringify([scenario.scenario_id, scenario.revision])));
    const seen = new Set();
    const receipts = detail.reports.filter(saved => {
      const receipt = saved.receipt;
      const key = JSON.stringify([saved.scenario_id, saved.revision]);
      const receiptKey = JSON.stringify([key, receipt.artifact_id]);
      if (!approvedKeys.has(key) || receipt.framework !== detail.run.framework ||
          receipt.artifact_contents_verified !== true || receipt.generated_test_execution_verified !== true ||
          seen.has(receiptKey)) return false;
      seen.add(receiptKey);
      return true;
    });
    return {
      requirement, review: detail.review.find(row => row.requirement_id === requirement.id)?.review_status ?? 'pending',
      scenarios, approvals, receipts
    };
  });
}
