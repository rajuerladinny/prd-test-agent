export type StepAction = 'open' | 'click' | 'fill' | 'select' | 'check' | 'reload' | 'text' | 'hidden';
export type StepFormat = 'draft' | 'interaction';
export interface EditableStep { action: StepAction; target: string; expected: string }
export const actionNames: Record<StepAction,string> = {
  open:'Open page', click:'Click element', fill:'Fill in field', select:'Choose option', check:'Tick box or radio', reload:'Reload page', text:'Check text', hidden:'Check hidden'
};
const sizes: Record<StepAction,number> = {open:2,click:2,fill:3,select:3,check:2,reload:1,text:3,hidden:2};

/** What the second box of a step holds, or null when the step has only a target. */
export const valueLabels: Partial<Record<StepAction,string>> = {
  fill:'Value to type', select:'Option label', text:'Expected text'
};

export function readSteps(source:string, format:StepFormat): EditableStep[] | null {
  try {
    const rows: unknown = JSON.parse(source);
    if (!Array.isArray(rows)) return null;
    return rows.map(row=>{
      if (format==='draft') {
        if (!Array.isArray(row) || !Object.hasOwn(sizes,row[0]) ||
            row.length!==sizes[row[0] as StepAction] || !row.every(value=>typeof value==='string')) throw Error();
        return {action:row[0] as StepAction,target:row[1] ?? '',expected:row[2] ?? ''};
      }
      if (!row || !['click','reload','text'].includes(row.action)) throw Error();
      const keys = row.action==='reload' ? ['action'] : row.action==='text' ? ['action','test_id','expected_text'] : ['action','test_id'];
      if (Object.keys(row).length!==keys.length || !keys.every(key=>typeof row[key]==='string')) throw Error();
      return {action:row.action as StepAction,target:row.test_id ?? '',expected:row.expected_text ?? ''};
    });
  } catch {return null;}
}

export function writeSteps(rows:EditableStep[], format:StepFormat): string {
  return JSON.stringify(rows.map(row=>{
    if (format==='draft') {
      if (row.action==='reload') return [row.action];
      if (sizes[row.action]===3) return [row.action,row.target,row.expected];
      return [row.action,row.target];
    }
    if (row.action==='reload') return {action:'reload'};
    if (row.action==='text') return {action:'text',test_id:row.target,expected_text:row.expected};
    return {action:row.action,test_id:row.target};
  }),null,2);
}
