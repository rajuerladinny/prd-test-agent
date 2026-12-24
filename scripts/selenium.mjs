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
// Date and time inputs take typed keys in the browser's locale order, so set those
// values directly in their standard format (2027-01-31), as the other frameworks do.
export async function fillField(driver, css, value) {
  const el = await visible(driver, css);
  const type = await el.getAttribute('type');
  if (['date', 'time', 'month', 'week', 'datetime-local'].includes(type)) {
    await driver.executeScript(
      "const [el, value] = arguments;" +
      "Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, value);" +
      "for (const name of ['input', 'change']) el.dispatchEvent(new Event(name, {bubbles: true}));", el, value);
    assert.equal(await el.getAttribute('value'), value);
    return;
  }
  await el.clear();
  await el.sendKeys(value);
}
export async function selectLabel(driver, css, label) {
  const el = await visible(driver, css);
  for (const option of await el.findElements(By.css('option'))) {
    if ((await option.getText()).trim() === label) return option.click();
  }
  assert.fail('No option labelled ' + JSON.stringify(label));
}
export async function checkBox(driver, css) {
  const el = await visible(driver, css);
  if (!await el.isSelected()) await el.click();
  assert.equal(await el.isSelected(), true);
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
