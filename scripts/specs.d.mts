export type SpecFramework = 'playwright' | 'cypress' | 'selenium';
export interface SpecFile { path: string; content: string }
export function slug(text: string, index: number): string;
export function renderSpec(framework: SpecFramework, requirement: string, steps: unknown, index: number): {name: string; content: string};
export function buildFiles(framework: SpecFramework, rows: {text: string; steps: unknown; approved: boolean}[],
  folder?: string, repository?: string): SpecFile[];
export function crc32(bytes: Uint8Array): number;
export function zip(files: SpecFile[]): Uint8Array;
