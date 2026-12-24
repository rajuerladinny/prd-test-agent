import {execFile} from 'node:child_process';
import {once} from 'node:events';
import {readFile} from 'node:fs/promises';
import http from 'node:http';

/** Run an insurance plan, the reviewed one by default, against one version of the page. */
export async function runQuotePlan(html, planFile = 'examples/home-insurance-plan.json') {
  const server = http.createServer((_, res) => { res.setHeader('Content-Type', 'text/html; charset=utf-8'); res.end(html); });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  try {
    const env = {...process.env, TARGET_URL: 'http://127.0.0.1:' + server.address().port};
    const output = await new Promise(done => execFile(process.execPath,
      ['scripts/run.mjs', 'examples/home-insurance.md', planFile], {env},
      (error, stdout, stderr) => done({code: error?.code ?? 0, stdout, stderr})));
    const folder = output.stdout.match(/results\/run-\w+/)?.[0];
    if (!folder) throw Error(output.stderr || 'The runner did not report a results folder.');
    return {code: output.code, folder, rows: JSON.parse(await readFile(folder + '/results.json', 'utf8'))};
  } finally {
    server.closeAllConnections();
    server.close();
  }
}
