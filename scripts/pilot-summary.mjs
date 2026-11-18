import { appendFile, readFile, readdir } from 'node:fs/promises';
let summary = '## PRD feature verification\n\n';
const runs = await readdir('results').catch(error => {
  if (error.code === 'ENOENT') return [];
  throw error;
});
let found = false;
for (const run of runs) {
  let rows;
  try {
    rows = JSON.parse(await readFile('results/' + run + '/results.json', 'utf8'));
  } catch (error) {
    if (error.code === 'ENOENT') continue;
    throw error;
  }
  found = true;
  summary += '| Criterion | Framework | Outcome |\n|---|---|---|\n';
  for (const row of rows) summary += '| ' + row.id + ' | ' + row.framework + ' | ' + row.status + ' |\n';
}
if (!found) summary += 'Execution ended before a requirement report was available. See the job log.\n';
await appendFile(process.env.GITHUB_STEP_SUMMARY, summary);
