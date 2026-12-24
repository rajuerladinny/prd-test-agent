import type {EditableStep} from '../steps';

/** One step the way a reviewer would say it out loud. */
export function StepSentence({step: {action, target, expected}}: {step: EditableStep}) {
  const item = <code>{target}</code>;
  const value = <strong>{expected}</strong>;
  switch (action) {
    case 'open': return <>Open {item}</>;
    case 'click': return <>Click {item}</>;
    case 'fill': return <>Type {value} into {item}</>;
    case 'select': return <>Choose {value} in {item}</>;
    case 'check': return <>Tick {item}</>;
    case 'reload': return <>Refresh the page</>;
    case 'text': return <>Check that {item} says {value}</>;
    case 'hidden': return <>Check that {item} is not shown</>;
  }
}
