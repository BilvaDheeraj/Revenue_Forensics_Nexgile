import { el } from './utils.js?v=5';

let lastFocused = null;

function trapFocus(container, event) {
  if (event.key !== 'Tab') return;
  const focusables = container.querySelectorAll('button, [href], input, [tabindex]:not([tabindex="-1"])');
  if (!focusables.length) return;
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

export function openDrawer(title, bodyNodes) {
  const drawer = document.getElementById('evidence-drawer');
  const scrim = document.getElementById('drawer-scrim') || document.getElementById('scrim');
  const titleEl = document.getElementById('drawer-title');
  const bodyEl = document.getElementById('drawer-body');
  if (!drawer || !scrim || !titleEl || !bodyEl) return;

  lastFocused = document.activeElement;
  titleEl.textContent = title;
  bodyEl.textContent = '';
  bodyNodes.forEach((n) => bodyEl.appendChild(n));

  scrim.hidden = false;
  drawer.hidden = false;
  document.getElementById('btn-close-drawer')?.focus();
}

export function openShortcutsModal() {
  const modal = document.getElementById('shortcuts-modal');
  const scrim = document.getElementById('scrim');
  if (!modal || !scrim) return;
  lastFocused = document.activeElement;
  scrim.hidden = false;
  modal.hidden = false;
  document.getElementById('btn-close-modal')?.focus();
}

export function closeOverlays() {
  const drawer = document.getElementById('evidence-drawer');
  const modal = document.getElementById('shortcuts-modal');
  const scrim = document.getElementById('scrim');
  if (drawer) drawer.hidden = true;
  if (modal) modal.hidden = true;
  if (scrim) scrim.hidden = true;
  if (lastFocused && typeof lastFocused.focus === 'function') {
    lastFocused.focus();
  }
  lastFocused = null;
}

export function initOverlays() {
  const scrim = document.getElementById('scrim');
  const drawer = document.getElementById('evidence-drawer');
  const modal = document.getElementById('shortcuts-modal');
  document.getElementById('btn-close-drawer')?.addEventListener('click', closeOverlays);
  document.getElementById('btn-close-modal')?.addEventListener('click', closeOverlays);
  scrim?.addEventListener('click', closeOverlays);
  drawer?.addEventListener('keydown', (e) => trapFocus(drawer, e));
  modal?.addEventListener('keydown', (e) => trapFocus(modal, e));
}

export function buildDetailRow(label, value) {
  return el('div', { class: 'glass-card' },
    el('div', { class: 'caption' }, label),
    el('div', { class: 'secondary' }, String(value ?? '—')),
  );
}
