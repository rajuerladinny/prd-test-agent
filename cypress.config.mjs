import { defineConfig } from 'cypress';
export default defineConfig({
  video: false,
  e2e: { supportFile: false, specPattern: 'results/run-*/*.cy.ts' }
});
