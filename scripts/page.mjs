// Reads one web page for the draft command: fields, buttons, test IDs and visible text.
// It opens the page and looks. It never clicks, types or submits, and it leaves out
// page scripts and the values typed into fields.
import {readFile} from 'node:fs/promises';
import {basename} from 'node:path';

const FILE_ORIGIN = 'http://page.local';

/** Where a plan opens an HTML file. run.mjs serves the file at the same path. */
export function filePath(file) {
  return '/' + encodeURIComponent(basename(file));
}

// Runs inside the page.
function collect() {
  const clean = (text, limit) => (text ?? '').replace(/\s+/g, ' ').trim().slice(0, limit);
  const visible = el => el.checkVisibility({visibilityProperty: true}) && el.getClientRects().length > 0;
  const all = [];
  (function walk(root) {
    for (const el of root.querySelectorAll('*')) { all.push(el); if (el.shadowRoot) walk(el.shadowRoot); }
  })(document);
  const isField = el => el.matches('input, select, textarea');
  // A <label> can wrap its own field, so drop the field's text (such as option names).
  const labelText = label => {
    const copy = label.cloneNode(true);
    copy.querySelectorAll('input, select, textarea, script, style').forEach(child => child.remove());
    return copy.textContent;
  };
  const label = el => {
    const named = (el.getAttribute('aria-labelledby') ?? '').split(/\s+/).filter(Boolean)
      .map(id => el.getRootNode().getElementById?.(id)?.textContent).filter(Boolean).join(' ');
    return clean(named || el.getAttribute('aria-label') || [...(el.labels ?? [])].map(labelText).join(' ')
      || el.getAttribute('placeholder'), 200);
  };
  const describe = el => {
    const tag = el.tagName.toLowerCase();
    const item = {tag, visible: visible(el)};
    if (el.dataset.testid) item.testId = el.dataset.testid;
    if (tag === 'input') item.type = el.type;
    if (el.getAttribute('role')) item.role = el.getAttribute('role');
    if (isField(el)) {
      if (label(el)) item.label = label(el);
      const group = clean(el.closest('fieldset')?.querySelector('legend')?.textContent, 200);
      if (group) item.group = group;
      if (tag === 'select') {
        item.options = [...el.options].filter(o => !o.disabled).map(o => clean(o.label, 200));
        item.selected = clean(el.selectedOptions[0]?.label, 200);
      }
      if (['checkbox', 'radio'].includes(el.type)) item.checked = el.checked;
      for (const name of ['min', 'max', 'step', 'maxlength', 'pattern']) if (el.hasAttribute(name)) item[name] = el.getAttribute(name);
      if (el.required) item.required = true;
    } else {
      const text = item.visible ? clean(el.innerText, 300) : '';
      if (text) item.text = text;
      if (label(el)) item.label = label(el);
    }
    if (el.disabled) item.disabled = true;
    const parent = el.parentElement?.closest('[data-testid]')?.dataset.testid;
    if (parent) item.inside = parent;
    return item;
  };
  const control = el => isField(el) ? el.type !== 'hidden' : el.matches('button, a[href], [role=button]');
  return {
    title: clean(document.title, 200),
    elements: all.filter(el => el.dataset?.testid).map(describe),
    withoutTestId: all.filter(el => !el.dataset?.testid && control(el) && visible(el)).map(describe).slice(0, 100),
    text: clean(document.body?.innerText, 8000)
  };
}

/** Describe the page at an http(s) URL or in a local HTML file. */
export async function readPage(source, {timeout = 15000} = {}) {
  const remote = /^https?:\/\//i.test(source);
  const {chromium} = await import('playwright');
  let address, html;
  if (remote) {
    address = new URL(source);
    if (address.username || address.password) throw Error('Remove the user name and password from the page URL.');
    address.hash = '';
  } else {
    html = await readFile(source, 'utf8');
    address = new URL(filePath(source), FILE_ORIGIN);
  }
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(timeout);
    if (!remote) await page.route(FILE_ORIGIN + '/**', route => new URL(route.request().url()).pathname === address.pathname
      ? route.fulfill({contentType: 'text/html; charset=utf-8', body: html}) : route.fulfill({status: 404, body: ''}));
    const response = await page.goto(address.href, {waitUntil: 'load'});
    if (response && !response.ok()) throw Error('The page answered with HTTP ' + response.status() + '.');
    // Single-page apps often draw their form after the load event.
    await page.waitForLoadState('networkidle', {timeout: 5000}).catch(() => {});
    const landed = new URL(page.url());
    if (landed.origin !== address.origin) {
      throw Error('The page sent the browser to ' + landed.origin + ', which may be a sign-in page. Save the page as an HTML file and use that instead.');
    }
    const found = await page.evaluate(collect);
    if (!found.elements.length) throw Error('No data-testid attributes were found on the page. Tests need them to find fields and buttons.');
    return {path: landed.pathname + landed.search, requestedPath: address.pathname + address.search, ...found};
  } finally {
    await browser.close();
  }
}
