import test from 'node:test';
import assert from 'node:assert/strict';
import {readSteps,writeSteps} from '../review/steps.ts';

test('visual editor round-trips every supported existing draft action',()=>{
  const source=JSON.stringify([['open','/?state=shipped'],['fill','name','A "quoted" name'],['select','size','Large'],['check','terms'],['click','cancel'],['reload'],['text','status','Cancelled'],['hidden','cancel']]);
  assert.deepEqual(JSON.parse(writeSteps(readSteps(source,'draft'),'draft')),JSON.parse(source));
});
test('approval interactions retain their object contract and step order',()=>{
  const source=JSON.stringify([{action:'text',test_id:'status',expected_text:'Pending'},{action:'click',test_id:'cancel'},{action:'reload'}]);
  const rows=readSteps(source,'interaction');
  assert.deepEqual(JSON.parse(writeSteps(rows,'interaction')),JSON.parse(source));
  assert.deepEqual(JSON.parse(writeSteps([...rows].reverse(),'interaction')),JSON.parse(source).reverse());
});
test('invalid or unsupported data stays in JSON editing instead of losing fields',()=>{
  for(const source of ['invalid','{}','[["unknown"]]','[["text","id"]]','[["fill","id"]]'])
    assert.equal(readSteps(source,'draft'),null);
  assert.equal(readSteps('[{"action":"reload","unexpected":true}]','interaction'),null);
  assert.equal(readSteps('[{"action":"open","test_id":"/"}]','interaction'),null);
});
