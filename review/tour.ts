// Lightweight guided tour for the public demo: spotlight + step card, no dependencies.
export interface TourStep { selectors?: string[]; title: string; text: string }

const state: { steps: TourStep[]; index: number; nodes: HTMLElement[] } = { steps: [], index: 0, nodes: [] };

function target(step: TourStep): HTMLElement | null {
  for (const selector of step.selectors ?? []) {
    const element = document.querySelector<HTMLElement>(selector);
    if (element && element.getClientRects().length) return element;
  }
  return null;
}

export function tourSeen(name: string): boolean {
  try { return localStorage.getItem('tourSeen:' + name) === '1'; } catch { return true; }
}

function markSeen(name: string) {
  try { localStorage.setItem('tourSeen:' + name, '1'); } catch { /* storage unavailable */ }
}

export function endTour() {
  state.nodes.forEach(node => node.remove());
  state.nodes = [];
}

export function startTour(name: string, steps: TourStep[]) {
  endTour();
  state.steps = steps.filter(step => !step.selectors || target(step));
  state.index = 0;
  const shade = document.createElement('div'); shade.className = 'tour-shade';
  const spot = document.createElement('div'); spot.className = 'tour-spot';
  const tip = document.createElement('div'); tip.className = 'tour-tip';
  tip.setAttribute('role', 'dialog'); tip.setAttribute('aria-modal', 'true'); tip.setAttribute('aria-labelledby', 'tour-title'); tip.tabIndex = -1;
  tip.innerHTML = '<div class="tour-dots"></div><h3 id="tour-title"></h3><p class="tour-text"></p>' +
    '<div class="tour-row"><span class="tour-count"></span><button type="button" data-tour="skip">Skip</button>' +
    '<button type="button" data-tour="back">Back</button><button type="button" class="primary" data-tour="next">Next</button></div>';
  tip.addEventListener('click', event => {
    const action = (event.target as HTMLElement).closest<HTMLElement>('[data-tour]')?.dataset.tour;
    if (action === 'skip') endTour();
    if (action === 'back') go(-1);
    if (action === 'next') go(1);
  });
  document.body.append(shade, spot, tip);
  state.nodes = [shade, spot, tip];
  markSeen(name);
  show();
}

function go(delta: number) {
  const next = state.index + delta;
  if (next < 0) return;
  if (next >= state.steps.length) { endTour(); return; }
  state.index = next;
  show();
}

function show() {
  const tip = state.nodes[2]; if (!tip) return;
  const step = state.steps[state.index], last = state.index === state.steps.length - 1;
  tip.querySelector('#tour-title')!.textContent = step.title;
  tip.querySelector('.tour-text')!.textContent = step.text;
  tip.querySelector('.tour-count')!.textContent = `${state.index + 1} of ${state.steps.length}`;
  tip.querySelector('.tour-dots')!.innerHTML = state.steps.map((_, i) => `<i class="${i === state.index ? 'on' : ''}"></i>`).join('');
  (tip.querySelector('[data-tour="back"]') as HTMLElement).hidden = state.index === 0;
  tip.querySelector('[data-tour="next"]')!.textContent = last ? 'Got it' : 'Next';
  const element = target(step);
  element?.scrollIntoView({ block: 'center' });
  requestAnimationFrame(() => { position(element); tip.focus({ preventScroll: true }); });
}

function position(element: HTMLElement | null) {
  const [, spot, tip] = state.nodes; if (!tip) return;
  const vw = innerWidth, vh = innerHeight, tw = tip.offsetWidth, th = tip.offsetHeight;
  if (!element) {
    spot.className = 'tour-spot center';
    Object.assign(spot.style, { left: '', top: '', width: '', height: '' });
    Object.assign(tip.style, { left: Math.max(16, (vw - tw) / 2) + 'px', top: Math.max(16, (vh - th) / 2) + 'px' });
    return;
  }
  const r = element.getBoundingClientRect(), pad = 6;
  spot.className = 'tour-spot';
  Object.assign(spot.style, { left: r.left - pad + 'px', top: r.top - pad + 'px', width: r.width + pad * 2 + 'px', height: r.height + pad * 2 + 'px' });
  let top = r.bottom + pad + 12;
  if (top + th > vh - 12) top = r.top - pad - 12 - th;
  if (top < 12) top = Math.min(vh - th - 12, Math.max(12, r.bottom + pad + 12));
  const left = Math.min(vw - tw - 16, Math.max(16, r.left + r.width / 2 - tw / 2));
  Object.assign(tip.style, { left: left + 'px', top: top + 'px' });
}

const reposition = () => { if (state.nodes.length) position(target(state.steps[state.index])); };
addEventListener('resize', reposition);
addEventListener('scroll', reposition, true);
document.addEventListener('keydown', event => {
  if (!state.nodes.length) return;
  if (event.key === 'Escape') endTour();
  if (event.key === 'ArrowRight') go(1);
  if (event.key === 'ArrowLeft') go(-1);
});
