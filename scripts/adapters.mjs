import { writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

export const frameworks = ['playwright', 'cypress', 'selenium'];

function selector(id) {
  return '[data-testid="' + Array.from(id, c => '\\' + c.codePointAt(0).toString(16) + ' ').join('') + '"]';
}

export function generate(framework, id, steps) {
  const lines = steps.map(([op, target, expected]) => {
    const value = JSON.stringify(target);
    const text = JSON.stringify(expected);
    if (framework === 'playwright') {
      const locator = 'page.getByTestId(' + value + ')';
      switch (op) {
        case 'open': return 'await page.goto(' + value + ')';
        case 'reload': return 'await page.reload()';
        case 'click': return 'await ' + locator + '.click()';
        case 'fill': return 'await ' + locator + '.fill(' + text + ')';
        case 'select': return 'await ' + locator + '.selectOption({label:' + text + '})';
        case 'check': return 'await ' + locator + '.check()';
        case 'hidden': return 'await ' + locator + '.waitFor({state:"hidden"})';
        case 'text': return 'await assertText(' + locator + ', ' + text + ')';
      }
    }
    const css = target && JSON.stringify(selector(target));
    if (framework === 'cypress') {
      switch (op) {
        case 'open': return 'cy.visit(' + value + ')';
        case 'reload': return 'cy.reload()';
        case 'click': return 'cy.get(' + css + ').click()';
        case 'fill': return 'cy.get(' + css + ').clear().type(' + text + ', {parseSpecialCharSequences:false})';
        case 'select': return 'cy.get(' + css + ').select(' + text + ')';
        case 'check': return 'cy.get(' + css + ').check()';
        case 'hidden': return 'cy.get("body").should(body => expect(body.find(' + css + ').filter(":visible")).to.have.length(0))';
        case 'text': return 'cy.get(' + css + ').should("be.visible").should(el => expect(el.text().trim()).to.equal(' + text + '))';
      }
    }
    switch (op) {
      case 'open': return 'await driver.get(new URL(' + value + ', baseURL).href)';
      case 'reload': return 'await driver.navigate().refresh()';
      case 'click': return 'await (await visible(driver, ' + css + ')).click()';
      case 'fill': return 'await fillField(driver, ' + css + ', ' + text + ')';
      case 'select': return 'await selectLabel(driver, ' + css + ', ' + text + ')';
      case 'check': return 'await checkBox(driver, ' + css + ')';
      case 'hidden': return 'await waitHidden(driver, ' + css + ')';
      case 'text': return 'await expectText(driver, ' + css + ', ' + text + ')';
    }
  });
  const body = lines.map(line => '  ' + line + ';').join('\n');
  if (framework === 'cypress') return 'it(' + JSON.stringify(id) + ', () => {\n' + body + '\n});\n';
  if (framework === 'selenium') return 'import type { WebDriver } from "selenium-webdriver";\nimport { visible, waitHidden, expectText, fillField, selectLabel, checkBox } from "../../scripts/selenium.mjs";\nexport async function run(driver: WebDriver, baseURL: string) {\n' + body + '\n}\n';
  return 'import type { Page } from "playwright";\nimport { assertText } from "../../scripts/assertions.mjs";\nexport async function run(page: Page) {\n' + body + '\n}\n';
}

// Browser startup errors reach the caller as runner errors. Assertion failures
// are returned separately once a generated scenario has started executing.
export async function execute(framework, file, baseURL, out, id) {
  if (framework === 'cypress') {
    const { default: cypress } = await import('cypress');
    const result = await cypress.run({spec: file, config: {
      baseUrl: baseURL, screenshotsFolder: resolve(out, 'screenshots'),
      trashAssetsBeforeRuns: false
    }});
    const run = result.runs?.[0];
    const test = run?.tests?.[0];
    if (!test || run.error) throw Error(run?.error || result.message || 'Cypress did not return a test result.');
    if (test.state === 'passed') return {};
    if (test.state !== 'failed') throw Error('Cypress scenario did not execute.');
    const screenshot = run.screenshots?.[0]?.path;
    const { relative } = await import('node:path');
    return {detail: test.displayError || test.attempts?.at(-1)?.error?.message || 'Cypress assertion failed', screenshot: screenshot && relative(out,screenshot)};
  }
  const spec = await import(pathToFileURL(file));
  let session, page;
  if (framework === 'playwright') {
    const { chromium } = await import('playwright');
    session = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined});
  } else {
    const { createDriver } = await import('./selenium.mjs');
    session = await createDriver();
  }
  try {
    if (framework === 'playwright') {
      page = await session.newPage({baseURL});
      page.setDefaultTimeout(5000);
    }
    try {
      await spec.run(page || session, baseURL);
      return {};
    } catch (error) {
      const failure = {detail: error.message};
      const screenshot = id + '.png';
      const path = resolve(out, screenshot);
      try {
        if (page) await page.screenshot({path});
        else await writeFile(path, await session.takeScreenshot(), 'base64');
        failure.screenshot = screenshot;
      } catch { /* Preserve the original assertion when capture fails. */ }
      return failure;
    }
  } finally {
    if (framework === 'playwright') await session.close();
    else await session.quit();
  }
}
