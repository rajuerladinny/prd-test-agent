import test from 'node:test';
import assert from 'node:assert/strict';
import {filterRuns, traceabilityRows, runStatusLabels} from '../review/workspace/dashboard.mjs';

const run={id:'run-abc',repository:'Team/Store',framework:'playwright',status:'approved',requirements:[]};
const detail=()=>({
  run,
  requirements:[{id:'REQ-001',text:'Order is pending',source_line:2},{id:'REQ-002',text:'Order is shipped',source_line:3}],
  review:[{requirement_id:'REQ-001',review_status:'approved'}],
  scenarios:[{scenario_id:'SC-1',requirement_id:'REQ-001'}],
  approvals:[{scenario:{scenario_id:'SC-1',revision:'a'.repeat(40),framework:'playwright'}}],
  reports:[]
});
const report=(changes={})=>({
  scenario_id:'SC-1',revision:'a'.repeat(40),
  receipt:{artifact_id:1,framework:'playwright',artifact_contents_verified:true,generated_test_execution_verified:true},...changes
});

test('history combines case-insensitive search and exact filters without changing order',()=>{
  const runs=[run,{...run,id:'run-def',framework:'cypress',status:'failed'}, {...run,id:'other',repository:null}];
  assert.deepEqual(filterRuns(runs,' TEAM ','playwright','approved'),[run]);
  assert.deepEqual(filterRuns(runs,'run-'),runs.slice(0,2));
  assert.equal(filterRuns(runs,'missing').length,0);
  assert.equal(runs.length,3);
  assert.equal(runStatusLabels.approved,'Approved for execution');
});
test('traceability retains uncovered requirements and separates review from evidence',()=>{
  const data=detail();
  const rows=traceabilityRows(data);
  assert.equal(rows[0].review,'approved');
  assert.equal(rows[0].receipts.length,0);
  assert.equal(rows[1].review,'pending');
  assert.deepEqual(rows[1].scenarios,[]);
});
test('receipt requires matching scenario, revision, framework and both verified flags',()=>{
  const data=detail();
  const good=report();
  data.reports=[
    good,good,
    report({scenario_id:'unknown'}),
    report({revision:'b'.repeat(40)}),
    report({receipt:{...good.receipt,framework:'cypress'}}),
    report({receipt:{...good.receipt,artifact_contents_verified:false}}),
    report({receipt:{...good.receipt,generated_test_execution_verified:false}})
  ];
  assert.deepEqual(traceabilityRows(data)[0].receipts,[good]);
  data.approvals=[];
  assert.equal(traceabilityRows(data)[0].receipts.length,0);
});
test('approval from another framework cannot authorize receipt matching',()=>{
  const data=detail();
  data.approvals[0].scenario.framework='selenium';
  data.reports=[report()];
  assert.equal(traceabilityRows(data)[0].receipts.length,0);
});
