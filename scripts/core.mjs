export function criteria(markdown) {
  const section = markdown.match(/^## Acceptance criteria\s*\n([\s\S]*?)(?=^#{1,2} |(?![\s\S]))/im)?.[1] ?? '';
  const rows = section.split(/\r?\n/).map(s => s.match(/^\s*[-*]\s+(.+)/)?.[1]?.trim()).filter(Boolean);
  if (!rows.length || new Set(rows).size !== rows.length) throw Error('Use unique bullets under ## Acceptance criteria.');
  return rows;
}
// Every step a reviewed plan may use, and how many values each one carries.
// fill, select and check act on a form; text and hidden are the assertions.
export const stepSizes = {open:2, click:2, fill:3, select:3, check:2, reload:1, text:3, hidden:2};

export function validate(steps) {
  if (!Array.isArray(steps) || steps[0]?.[0] !== 'open') throw Error('Begin with an open step.');
  for (const row of steps) {
    if (!Array.isArray(row) || !Object.hasOwn(stepSizes, row[0]) || stepSizes[row[0]] !== row.length || !row.every(v => typeof v === 'string' && v.length)) throw Error('Invalid step: '+JSON.stringify(row));
    if (row[0] === 'open' && (!row[1].startsWith('/') || new URL(row[1],'http://demo.local').origin !== 'http://demo.local')) throw Error('Use a same-site path.');
  }
  if (!['hidden','text'].includes(steps.at(-1)[0])) throw Error('Finish with an assertion.');
}
