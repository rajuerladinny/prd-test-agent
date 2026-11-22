import type { Framework } from '../types';

interface Props {
  value: Framework;
  onChange: (framework: Framework) => void;
}

const frameworks: Record<Framework, string> = {
  playwright: 'Playwright', cypress: 'Cypress', selenium: 'Selenium'
};

export function FrameworkSelect({value, onChange}: Props) {
  return <label data-tour="framework">Test framework
    <select value={value} onChange={event => onChange(event.target.value as Framework)}>
      {Object.entries(frameworks).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
    </select>
  </label>;
}
