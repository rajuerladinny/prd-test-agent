// Draft command checks that need no browser, key or network. AI replies are made up.
import test from 'node:test';
import assert from 'node:assert/strict';
import {checkSteps, draftPlan} from './draft.mjs';
import {ask, Budget, CapReached, choose} from './providers.mjs';

const prd = '# Loan\n## Acceptance criteria\n- A loan of £500 costs £12.50 a month.\n- An unsigned form shows no cost.\n- An empty amount shows an error.';
const page = {path: '/loan', requestedPath: '/loan', title: 'Loan', withoutTestId: [], text: 'Amount Term 1 year Signed Get cost', elements: [
  {testId: 'amount', tag: 'input', type: 'number', visible: true},
  {testId: 'term', tag: 'select', visible: true, options: ['1 year']},
  {testId: 'signed', tag: 'input', type: 'checkbox', visible: true},
  {testId: 'go', tag: 'button', visible: true},
  {testId: 'banner', tag: 'p', visible: true},
  {testId: 'result', tag: 'div', visible: false},
  {testId: 'cost', tag: 'p', visible: false, inside: 'result'},
  {testId: 'row', tag: 'p', visible: true}, {testId: 'row', tag: 'p', visible: true}
]};
const good = [['open', '/loan'], ['fill', 'amount', '500'], ['select', 'term', '1 year'], ['check', 'signed'], ['click', 'go'], ['text', 'cost', '£12.50']];
const none = {covers: 'none', steps: [], reason: 'The page does not show the message.'};
const answers = list => async () => ({drafts: list.map((item, i) => ({id: 'AC-' + (i + 1), reason: '', covers: 'full', ...item}))});

test('accept steps that use the page and the PRD', () => {
  checkSteps(good, page, prd);
  checkSteps([...good, ['click', 'signed'], ['click', 'go'], ['hidden', 'cost']], page, prd);
  checkSteps([...good, ['click', 'go'], ['hidden', 'result']], page, prd);
  checkSteps([['open', '/loan'], ['check', 'signed'], ['hidden', 'banner']], page, prd);
});

test('reject steps the page or the PRD does not support', () => {
  const end = ['text', 'cost', '£12.50'];
  const wrong = [
    [[['open', '/other'], end], /Only \/loan was read/],
    [[['open', '/loan'], ['click', 'missing'], end], /no test ID called missing/],
    [[['open', '/loan'], ['click', 'row'], end], /used 2 times/],
    [[['open', '/loan'], ['fill', 'go', 'x'], end], /not a field/],
    [[['open', '/loan'], ['fill', 'amount', 'lots'], end], /only takes a number/],
    [[['open', '/loan'], ['check', 'amount'], end], /not a checkbox/],
    [[['open', '/loan'], ['select', 'term', '9 years'], end], /no option/],
    [[['open', '/loan'], ['text', 'amount', '500']], /cannot be checked/],
    [[['open', '/loan'], ['text', 'cost', 'Please enter an amount']], /Neither the PRD nor the page/],
    [[['open', '/loan'], ['text', 'cost', '£12']], /Neither the PRD nor the page/],
    [[['open', '/loan'], ['text', 'cost', '12.50']], /Neither the PRD nor the page/],
    [[['open', '/loan'], ['click', 'go'], ['hidden', 'cost']], /already hidden/],
    [[...good, ['reload'], ['hidden', 'cost']], /already hidden/],
    [[['open', '/loan'], ['hover', 'go'], end], /Invalid step/],
    [[['open', '/loan'], ['click', 'go']], /Finish with an assertion/]
  ];
  for (const [steps, reason] of wrong) assert.throws(() => checkSteps(steps, page, prd), reason);
});

test('drafts are never approved, and empty or partial ones say why', async () => {
  const rows = await draftPlan({prd, page, askAI: answers([
    {steps: good, approved: true},
    {covers: 'part', steps: [...good, ['click', 'signed'], ['click', 'go'], ['hidden', 'cost']], reason: 'The\u001b[31m message\nis unknown.'},
    none])});
  assert.deepEqual(rows.map(row => row.approved), [false, false, false]);
  assert.deepEqual(rows[0], {text: 'A loan of £500 costs £12.50 a month.', steps: good, approved: false});
  assert.equal(rows[1].note, 'Covers only part of this requirement. The [31m message is unknown.');
  assert.deepEqual([rows[2].steps, rows[2].note], [[], 'Not drafted. The page does not show the message.']);
});

test('a rejected draft gets one correction, then is left empty', async () => {
  const requests = [];
  const bad = {id: 'AC-1', covers: 'full', steps: [['open', '/loan'], ['text', 'cost', 'Hello']], reason: ''};
  const rows = await draftPlan({prd, page, askAI: async ({user}) => {
    requests.push(JSON.parse(user));
    return requests.length === 1 ? {drafts: [bad, {...bad, id: 'AC-2'}, {...none, id: 'AC-3'}]}
      : {drafts: [{...bad, steps: good}, {...bad, id: 'AC-2'}]};
  }});
  assert.equal(requests.length, 2);
  assert.deepEqual(requests[1].requirements.map(row => row.id), ['AC-1', 'AC-2']);
  assert.match(requests[1].corrections[0].problem, /Neither the PRD nor the page/);
  assert.deepEqual(rows[0].steps, good);
  assert.deepEqual(rows[1].steps, []);
  assert.match(rows[1].note, /rejected: Neither the PRD nor the page/);
});

test('reaching the limit keeps finished drafts and explains the rest', async () => {
  const long = '## Acceptance criteria\n' + Array.from({length: 14}, (_, i) => '- Rule ' + i).join('\n');
  let calls = 0;
  const rows = await draftPlan({prd: long, page, askAI: async ({user}) => {
    if (++calls === 2) throw new CapReached('limit');
    return {drafts: JSON.parse(user).requirements.map(({id}) => ({...none, id}))};
  }});
  assert.equal(rows.length, 14);
  assert.match(rows[11].note, /does not show/);
  assert.equal(rows[12].note, 'Not drafted. The spending limit was reached.');
  await assert.rejects(draftPlan({prd: long, page, askAI: async () => { throw new CapReached('limit'); }}), CapReached);
});

const request = {system: 'Rules', user: '{}', schema: {type: 'object'}};
const claude = {provider: 'anthropic', model: 'test-model'};
const env = {ANTHROPIC_API_KEY: 'made-up-a', OPENAI_API_KEY: 'made-up-o'};
const reply = (body, status = 200) => async () => new Response(JSON.stringify(body), {status});

test('the limit is checked before any request is sent', async () => {
  let sent = 0;
  const budget = new Budget(0.01, {input: 4, output: 20});
  await assert.rejects(ask(claude, budget, request, {env, fetch: async () => { sent++; }}), CapReached);
  assert.equal(sent, 0);
  assert.equal(budget.spent, 0);
  for (const cap of [NaN, 0, -1, Infinity]) assert.throws(() => new Budget(cap, {input: 1, output: 1}));
});

test('even the largest possible answers stay under the limit', async () => {
  const price = {input: 4, output: 20};
  const budget = new Budget(0.5, price);
  const fetch = async (_, {body}) => {
    const max = JSON.parse(body).max_tokens;
    return new Response(JSON.stringify({stop_reason: 'end_turn', content: [{type: 'text', text: '{}'}],
      usage: {input_tokens: Buffer.byteLength(body), output_tokens: max}}));
  };
  let calls = 0;
  await assert.rejects(async () => { while (calls < 50) { await ask(claude, budget, request, {env, fetch}); calls++; } }, CapReached);
  assert.ok(calls > 0 && budget.spent <= 0.5);
});

test('a request that may have been billed counts in full, a refused one does not', async () => {
  const lost = new Budget(0.5, {input: 4, output: 20});
  await assert.rejects(ask(claude, lost, request, {env, fetch: async () => { throw TypeError('gone'); }}), /did not finish/);
  assert.ok(lost.spent > 0.3);
  const refused = new Budget(0.5, {input: 4, output: 20});
  await assert.rejects(ask(claude, refused, request, {env, fetch: reply({error: {type: 'authentication_error', message: 'bad key made-up-a'}}, 401)}),
    error => /HTTP 401 authentication_error/.test(error.message) && !error.message.includes('made-up'));
  assert.equal(refused.spent, 0);
});

test('both providers are called with their own format', async () => {
  const seen = [];
  const via = body => async (url, init) => { seen.push([url, init.headers, JSON.parse(init.body)]); return new Response(JSON.stringify(body)); };
  const budget = new Budget(0.5, {input: 1, output: 10});
  assert.deepEqual(await ask(claude, budget, request, {env, fetch: via({stop_reason: 'end_turn', usage: {input_tokens: 1000, output_tokens: 100},
    content: [{type: 'thinking', thinking: ''}, {type: 'text', text: '{"drafts":[]}'}]})}), {drafts: []});
  assert.ok(Math.abs(budget.spent - 0.002) < 1e-9);
  assert.deepEqual(await ask({provider: 'openai', model: 'test-model'}, budget, request, {env, fetch: via({usage: {prompt_tokens: 1000, completion_tokens: 100},
    choices: [{finish_reason: 'stop', message: {content: '{"drafts":[]}'}}]})}), {drafts: []});
  assert.ok(Math.abs(budget.spent - 0.004) < 1e-9);
  assert.equal(seen[0][0], 'https://api.anthropic.com/v1/messages');
  assert.equal(seen[0][1]['x-api-key'], 'made-up-a');
  assert.equal(seen[0][2].output_config.format.type, 'json_schema');
  assert.equal(seen[1][0], 'https://api.openai.com/v1/chat/completions');
  assert.equal(seen[1][1].Authorization, 'Bearer made-up-o');
  assert.equal(seen[1][2].response_format.json_schema.strict, true);
  for (const stop of ['refusal', 'max_tokens', 'schema_enforcement_failed'])
    await assert.rejects(ask(claude, budget, request, {env, fetch: reply({stop_reason: stop, content: [], usage: {input_tokens: 1, output_tokens: 1}})}), RegExp('stopped early: ' + stop));
});

test('the provider, model and price are never guessed', () => {
  assert.throws(() => choose({env: {}}), /Set ANTHROPIC_API_KEY or OPENAI_API_KEY/);
  assert.throws(() => choose({env}), /Both AI keys/);
  assert.throws(() => choose({provider: 'constructor', env}), /--provider/);
  assert.throws(() => choose({provider: 'openai', env: {ANTHROPIC_API_KEY: 'a'}}), /Set OPENAI_API_KEY/);
  assert.throws(() => choose({provider: 'openai', env}), /--model/);
  assert.throws(() => choose({provider: 'openai', model: 'some-model', env}), /No price is stored/);
  assert.throws(() => choose({provider: 'openai', model: 'some-model', price: '2', env}), /--price/);
  assert.deepEqual(choose({provider: 'openai', model: 'some-model', price: '2,10', env}).price, {input: 2, output: 10});
  assert.ok(choose({env: {ANTHROPIC_API_KEY: 'a'}}).price.output > 0);
});
