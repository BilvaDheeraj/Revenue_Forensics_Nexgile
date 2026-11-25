export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined) continue;
    if (k === 'class') {
      node.className = v;
    } else if (k === 'dataset') {
      for (const [dk, dv] of Object.entries(v)) {
        node.dataset[dk] = String(dv);
      }
    } else if (k.startsWith('aria') || k === 'role' || k === 'id' || k === 'type' || k === 'title' || k === 'placeholder' || k === 'tabindex') {
      node.setAttribute(k, String(v));
    } else {
      node[k] = v;
    }
  }
  for (const child of children) {
    if (child === null || child === undefined) continue;
    if (typeof child === 'string' || typeof child === 'number') {
      node.appendChild(document.createTextNode(String(child)));
    } else {
      node.appendChild(child);
    }
  }
  return node;
}

export function svgIcon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(ns, 'use');
  use.setAttribute('href', `#icon-${name}`);
  svg.appendChild(use);
  return svg;
}

export function fmtNum(val, digits = 1) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
  return new Intl.NumberFormat(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(Number(val));
}

export function fmtSignedPP(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
  const n = Number(val);
  const sign = n > 0 ? '+' : '';
  return `${sign}${fmtNum(n, 1)} pp`;
}

export function fmtPct(val, digits = 1) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
  return `${fmtNum(Number(val) * 100, digits)}%`;
}

export function storageGet(key, fallback = null) {
  try {
    return window.localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
}

export function storageSet(key, val) {
  try {
    window.localStorage.setItem(key, val);
  } catch {
    // Ignore storage denial in restricted environments
  }
}

export function showToast(msg) {
  const region = document.getElementById('toast-region');
  if (!region) return;
  const item = el('div', { class: 'toast' }, msg);
  region.appendChild(item);
  window.setTimeout(() => item.remove(), 2200);
}

export async function copyCommand(text) {
  try {
    await navigator.clipboard.writeText(text);
    showToast('Copied command to clipboard');
  } catch {
    showToast('Copy manually: ' + text);
  }
}

export function confidenceBadge(conf) {
  const map = {
    High: { cls: 'chip-pos', dots: '●●●' },
    Medium: { cls: 'chip-warn', dots: '●●○' },
    Low: { cls: 'chip-neutral', dots: '●○○' },
  };
  const info = map[conf] || map.Low;
  return el('span', { class: `chip ${info.cls}` }, `${conf || 'Low'} ${info.dots}`);
}

export function statusBadge(status) {
  const s = (status || '').toLowerCase();
  if (s === 'confirmed' || s === 'pass' || s === 'keep') {
    return el('span', { class: 'chip chip-pos' }, `✔ ${status}`);
  }
  if (s === 'refuted' || s === 'fail' || s === 'stop') {
    return el('span', { class: 'chip chip-neg' }, `✖ ${status}`);
  }
  if (s === 'warn' || s === 'change' || s === 'unclear') {
    return el('span', { class: 'chip chip-warn' }, `◆ ${status}`);
  }
  return el('span', { class: 'chip chip-neutral' }, `? ${status || 'Pending'}`);
}

export async function loadIconSprite() {
  try {
    const resp = await fetch('/static/icons.svg');
    if (!resp.ok) return;
    const text = await resp.text();
    const doc = new DOMParser().parseFromString(text, 'image/svg+xml');
    const svg = doc.documentElement;
    if (svg && svg.nodeName.toLowerCase() === 'svg') {
      const imported = document.importNode(svg, true);
      imported.setAttribute('class', 'sr-only');
      imported.setAttribute('aria-hidden', 'true');
      document.body.prepend(imported);
    }
  } catch {
    // Non-fatal fallback
  }
}
