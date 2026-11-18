export type Scenario = { text: string; steps: unknown; approved: boolean };
export type Editor = Scenario & { source: string };
export type Framework = 'playwright' | 'cypress' | 'selenium';

