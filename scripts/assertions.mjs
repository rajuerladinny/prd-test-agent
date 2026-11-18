import {strict as assert} from 'node:assert';
import {setTimeout as delay} from 'node:timers/promises';

export async function assertText(locator, expected) {
  await locator.waitFor();
  const deadline = Date.now() + 5000;
  let observed;
  do {
    observed = (await locator.textContent())?.trim();
    if (observed === expected) return;
    await delay(100);
  } while (Date.now() < deadline);
  assert.equal(observed, expected);
}
