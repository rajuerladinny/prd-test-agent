import { Builder, By, until } from 'selenium-webdriver';
import chrome from 'selenium-webdriver/chrome.js';
import { strict as assert } from 'node:assert';

export function createDriver() {
  const options = new chrome.Options().addArguments('--headless=new','--no-sandbox','--disable-dev-shm-usage');
  if (process.env.CHROMIUM_PATH) options.setChromeBinaryPath(process.env.CHROMIUM_PATH);
  return new Builder().forBrowser('chrome').setChromeOptions(options).build();
}
export async function visible(driver, css) {
  const el = await driver.wait(until.elementLocated(By.css(css)), 5000);
  return driver.wait(until.elementIsVisible(el), 5000);
}
export async function waitHidden(driver, css) {
  await driver.wait(async () => {
    const elements = await driver.findElements(By.css(css));
    for (const el of elements) if (await el.isDisplayed()) return false;
    return true;
  }, 5000);
}
export async function expectText(driver, css, expected) {
  const el = await visible(driver, css);
  let actual;
  try {
    await driver.wait(async () => {
      actual = (await el.getAttribute('textContent')).trim();
      return actual === expected;
    }, 5000);
  } catch (error) {
    if (error.name === 'TimeoutError') assert.equal(actual, expected);
    throw error;
  }
}
