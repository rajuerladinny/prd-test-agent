import { appendFile, cp, mkdtemp, readFile, realpath } from 'node:fs/promises';
import { isAbsolute, join, relative, resolve, sep } from 'node:path';
import { frameworks } from './adapters.mjs';
import { criteria, validate } from './core.mjs';

const env = process.env;
const workspace = await realpath(env.GITHUB_WORKSPACE);
async function inputPath(value) {
  if (!value || isAbsolute(value)) throw Error('Choose a file relative to the application checkout.');
  const path = await realpath(resolve(workspace, value));
  const fromRoot = relative(workspace, path);
  if (!fromRoot || fromRoot === '..' || fromRoot.startsWith('..' + sep) || isAbsolute(fromRoot)) {
    throw Error('Input must be inside the application checkout.');
  }
  return path;
}
const url = new URL(env.INPUT_PREVIEW);
if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password) {
  throw Error('Provide an HTTP or HTTPS feature preview URL without embedded credentials.');
}
const prd = await inputPath(env.INPUT_PRD);
const plan = await inputPath(env.INPUT_PLAN);
const document = JSON.parse(await readFile(plan, 'utf8'));
const framework = document.framework ?? 'playwright';
if (!frameworks.includes(framework)) throw Error('Unrecognized plan framework.');
const requirements = criteria(await readFile(prd, 'utf8'));
if (!Array.isArray(document.requirements) || requirements.length !== document.requirements.length ||
    document.requirements.some((item, i) => item.text !== requirements[i])) {
  throw Error('Review the plan against the current PRD.');
}
for (const item of document.requirements) if (item.approved === true) validate(item.steps);
const directory = await mkdtemp(join(env.RUNNER_TEMP, 'prd-pilot-'));
for (const path of ['package.json', 'package-lock.json', 'scripts', 'tsconfig.json', 'cypress.config.mjs']) {
  await cp(join(env.GITHUB_ACTION_PATH, path), join(directory, path), { recursive: true });
}
await cp(prd, join(directory, 'feature.md'));
await cp(plan, join(directory, 'plan.json'));
await appendFile(env.GITHUB_OUTPUT, 'directory=' + directory + '\nframework=' + framework + '\n');
