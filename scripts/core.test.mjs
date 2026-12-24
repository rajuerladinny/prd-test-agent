import test from 'node:test';
import assert from 'node:assert/strict';
import {criteria, validate} from './core.mjs';
import {assertText} from './assertions.mjs';
test('preserve requirement order and stop at the next heading',()=>{
  assert.deepEqual(criteria('# Feature\n## Acceptance criteria\n- First\n- Second\n## Notes\n- Ignore'),['First','Second']);
});
test('reject duplicate criteria',()=>assert.throws(()=>criteria('## Acceptance criteria\n- A\n- A')));
test('reject cross-origin paths and incomplete tests',()=>{
  for(const steps of [[['open','//elsewhere'],['hidden','id']],[['open','/'],['click','id']]]) assert.throws(()=>validate(steps));
});
test('genuine text assertion retries rendering',async()=>{
  let reads=0;
  await assertText({waitFor:async()=>{},textContent:async()=>++reads===1?'Pending':'Cancelled'},'Cancelled');
  assert.equal(reads,2);
});
test('form steps need a value and cannot end a scenario',()=>{
  const form=[['open','/'],['fill','postcode','AB10 1AA'],['select','excess','£250'],['check','confirm'],['click','submit'],['text','price','£186.00']];
  validate(form);
  for(const steps of [[['open','/'],['fill','postcode'],['text','a','b']],[['open','/'],['select','excess',''],['text','a','b']],
    [['open','/'],['check','a','b'],['text','a','b']],[['open','/'],['toString','a'],['text','a','b']],form.slice(0,4)])
    assert.throws(()=>validate(steps));
});
