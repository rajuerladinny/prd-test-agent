// OpenAI and Anthropic calls for the draft command, with a hard spending cap per run.
// Plain fetch on purpose: an SDK may resend a request by itself, and each resend can cost money.
import {readFile} from 'node:fs/promises';

const prices = JSON.parse(await readFile(new URL('./prices.json', import.meta.url), 'utf8'));
const MAX_OUTPUT = 16000;   // tokens per call, including the model's reasoning
const MIN_OUTPUT = 3000;    // below this an answer is likely to be cut off after we have paid for it
const HIDDEN_INPUT = 2000;  // room for tokens a provider adds around the request

export class CapReached extends Error {}

/** Keeps the worst possible cost of a run under the cap. */
export class Budget {
  constructor(cap, price) {
    if (!(Number.isFinite(cap) && cap > 0)) throw Error('Give --max-cost a dollar amount above 0.');
    if (!(price?.input > 0 && price?.output > 0)) throw Error('The model needs an input price and an output price.');
    Object.assign(this, {cap, price, spent: 0});
  }
  /** Output tokens this request may use. A token is at least one byte, so bytes are a safe upper bound. */
  reserve(body) {
    this.inputCost = (Buffer.byteLength(body) + HIDDEN_INPUT) * this.price.input / 1e6;
    const room = Math.floor((this.cap - this.spent - this.inputCost) * 1e6 / this.price.output);
    if (room < MIN_OUTPUT) throw new CapReached('The next AI call could pass the $' + this.cap.toFixed(2) + ' limit. $' + this.spent.toFixed(4) + ' is already counted.');
    this.output = Math.min(room, MAX_OUTPUT);
    // Count the worst case now. A call that fails half way may still be billed.
    this.held = this.inputCost + this.output * this.price.output / 1e6;
    this.spent += this.held;
    return this.output;
  }
  settle(input, output) {
    if (!Number.isFinite(input) || !Number.isFinite(output)) return;  // no usage reported: keep the worst case
    this.spent += (input * this.price.input + output * this.price.output) / 1e6 - this.held;
    this.held = 0;
  }
  /** The provider turned the request away before doing any work. */
  release() { this.spent -= this.held; this.held = 0; }
}

const vendors = {
  anthropic: {
    key: 'ANTHROPIC_API_KEY', url: 'https://api.anthropic.com/v1/messages',
    headers: key => ({'x-api-key': key, 'anthropic-version': '2023-06-01'}),
    body: (model, system, user, schema, max) => ({model, max_tokens: max, system, messages: [{role: 'user', content: user}],
      output_config: {effort: 'medium', format: {type: 'json_schema', schema}}}),
    read(reply) {
      const usage = reply.usage ?? {};
      return {input: usage.input_tokens + (usage.cache_creation_input_tokens ?? 0) + (usage.cache_read_input_tokens ?? 0),
        output: usage.output_tokens, stop: reply.stop_reason === 'end_turn' ? '' : reply.stop_reason,
        text: reply.content?.filter(block => block.type === 'text').at(-1)?.text};
    }
  },
  openai: {
    key: 'OPENAI_API_KEY', url: 'https://api.openai.com/v1/chat/completions',
    headers: key => ({Authorization: 'Bearer ' + key}),
    body: (model, system, user, schema, max) => ({model, max_completion_tokens: max,
      messages: [{role: 'system', content: system}, {role: 'user', content: user}],
      response_format: {type: 'json_schema', json_schema: {name: 'drafts', strict: true, schema}}}),
    read(reply) {
      const choice = reply.choices?.[0];
      const stop = choice?.message?.refusal ? 'refusal' : choice?.finish_reason;
      return {input: reply.usage?.prompt_tokens, output: reply.usage?.completion_tokens,
        stop: stop === 'stop' ? '' : stop, text: choice?.message?.content};
    }
  }
};
const DEFAULT_MODEL = {anthropic: 'claude-opus-5-6'};

/** Choose the provider, model and price. Reads the key only from the environment. */
export function choose({provider, model, price, env = process.env}) {
  if (!provider) {
    const ready = Object.keys(vendors).filter(name => env[vendors[name].key]);
    if (ready.length !== 1) throw Error(ready.length ? 'Both AI keys are set. Add --provider anthropic or --provider openai.'
      : 'Set ANTHROPIC_API_KEY or OPENAI_API_KEY first, or use --dry-run to see what would be sent.');
    provider = ready[0];
  }
  if (!Object.hasOwn(vendors, provider)) throw Error('Use --provider anthropic or --provider openai.');
  if (!env[vendors[provider].key]) throw Error('Set ' + vendors[provider].key + ' first.');
  model ||= DEFAULT_MODEL[provider];
  if (!model) throw Error('Add --model with the ' + provider + ' model to use.');
  if (price !== undefined) {
    const [input, output, ...rest] = price.split(',').map(Number);
    if (!(input > 0 && output > 0) || rest.length) throw Error('Write --price as input,output in dollars per million tokens, for example 2,10.');
    price = {input, output};
  } else if (Object.hasOwn(prices[provider], model)) {
    price = prices[provider][model];
  } else {
    throw Error('No price is stored for ' + model + ', so the spending limit cannot be checked. Add --price input,output from the provider\'s price page, in dollars per million tokens.');
  }
  return {provider, model, price};
}

/** One AI call. Returns parsed JSON or throws. Never retries. */
export async function ask({provider, model}, budget, {system, user, schema}, {env = process.env, fetch = globalThis.fetch} = {}) {
  const vendor = vendors[provider];
  const build = max => JSON.stringify(vendor.body(model, system, user, schema, max));
  const max = budget.reserve(build(MAX_OUTPUT));
  let response, reply;
  try {
    response = await fetch(vendor.url, {method: 'POST', redirect: 'error', signal: AbortSignal.timeout(280000),
      headers: {'content-type': 'application/json', ...vendor.headers(env[vendor.key])}, body: build(max)});
    reply = await response.json();
  } catch (error) {
    throw Error('The ' + provider + ' request did not finish: ' + (error.cause?.code ?? error.name) + '.');
  }
  if (!response.ok) {
    if (response.status < 500) budget.release();
    // The provider's message can repeat part of the key, so only its short error type is shown.
    const type = String(reply?.error?.type ?? '').replace(/[^\w-]/g, '').slice(0, 60);
    throw Error('The ' + provider + ' request was refused: HTTP ' + response.status + (type && ' ' + type) + '.');
  }
  const {input, output, stop, text} = vendor.read(reply);
  budget.settle(input, output);
  if (stop) throw Error('The AI stopped early: ' + String(stop).slice(0, 60) + '.');
  try { return JSON.parse(text); } catch { throw Error('The AI did not return valid JSON.'); }
}
