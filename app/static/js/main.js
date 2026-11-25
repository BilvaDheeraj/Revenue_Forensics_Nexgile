import { fetchApi } from './api.js';
import { closeOverlays, initOverlays, openShortcutsModal } from './drawer.js';
import { initAtmosphere, initPointerEffects } from './motion.js';
import { slugToIndex } from './router.js';
import { activateSlide, buildRail, renderAllSlides, SLIDES_META } from './slides.js';
import { storageGet, storageSet } from './utils.js';

let currentSlide = 0;

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  storageSet('nexgile-theme', theme);
}

function applyContrast(mode) {
  document.documentElement.dataset.contrast = mode;
  storageSet('nexgile-contrast', mode);
}

function goTo(idx) {
  currentSlide = activateSlide(idx);
}

async function loadState(bridgeDef = null) {
  const bridgeUrl = bridgeDef ? `/api/bridge?definition=${encodeURIComponent(bridgeDef)}` : '/api/bridge';
  const [
    health,
    meta,
    memo,
    claims,
    retention,
    revDefs,
    bridge,
    onboarding,
    price,
    referrals,
    initiatives,
    watch,
    dq,
    ledger,
    decisionsLog,
    notDone,
  ] = await Promise.all([
    fetchApi('/api/health'),
    fetchApi('/api/meta'),
    fetchApi('/api/memo'),
    fetchApi('/api/claims-check'),
    fetchApi('/api/retention-variants'),
    fetchApi('/api/revenue-definitions'),
    fetchApi(bridgeUrl, { force: Boolean(bridgeDef) }),
    fetchApi('/api/onboarding'),
    fetchApi('/api/price-europe'),
    fetchApi('/api/referrals'),
    fetchApi('/api/initiatives'),
    fetchApi('/api/watch'),
    fetchApi('/api/data-quality'),
    fetchApi('/api/ledger?limit=100'),
    fetchApi('/api/decisions-log'),
    fetchApi('/api/not-done'),
  ]);

  const chip = document.getElementById('status-chip');
  if (chip) {
    if (meta.ok) {
      const m = meta.data.items || {};
      chip.className = 'chip chip-pos';
      chip.textContent = `✔ Reproduced · ${m.git_commit || 'HEAD'}`;
    } else {
      chip.className = 'chip chip-warn';
      chip.textContent = health.ok && !health.data.db_exists ? '◆ Awaiting dataset' : '◆ Check DB status';
    }
  }

  return {
    health,
    meta,
    memo,
    claims,
    retention,
    revDefs,
    bridge,
    onboarding,
    price,
    referrals,
    initiatives,
    watch,
    dq,
    ledger,
    decisionsLog,
    notDone,
  };
}

function bindControls() {
  document.getElementById('btn-prev')?.addEventListener('click', () => goTo(currentSlide - 1));
  document.getElementById('btn-next')?.addEventListener('click', () => goTo(currentSlide + 1));
  document.getElementById('btn-help')?.addEventListener('click', openShortcutsModal);
  document.getElementById('btn-print')?.addEventListener('click', () => window.print());

  document.getElementById('btn-theme')?.addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    applyTheme(next);
  });

  document.getElementById('btn-contrast')?.addEventListener('click', () => {
    const next = document.documentElement.dataset.contrast === 'high' ? 'standard' : 'high';
    applyContrast(next);
  });

  document.getElementById('btn-fullscreen')?.addEventListener('click', () => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  });

  window.addEventListener('keydown', (e) => {
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
    if (e.key === 'Escape') { closeOverlays(); return; }
    if (e.key === '?') { openShortcutsModal(); return; }
    if (e.key === 'ArrowRight' || e.key === 'PageDown' || e.key === ' ') { e.preventDefault(); goTo(currentSlide + 1); }
    else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); goTo(currentSlide - 1); }
    else if (e.key === 'Home') { e.preventDefault(); goTo(0); }
    else if (e.key === 'End') { e.preventDefault(); goTo(SLIDES_META.length - 1); }
    else if (/^[1-9]$/.test(e.key)) { goTo(Number(e.key) - 1); }
    else if (e.key.toLowerCase() === 't') {
      applyTheme(document.documentElement.dataset.theme === 'light' ? 'dark' : 'light');
    } else if (e.key.toLowerCase() === 'h') {
      applyContrast(document.documentElement.dataset.contrast === 'high' ? 'standard' : 'high');
    } else if (e.key.toLowerCase() === 'f') {
      document.getElementById('btn-fullscreen')?.click();
    } else if (e.key.toLowerCase() === 'p') {
      window.print();
    }
  });

  let lastWheel = 0;
  window.addEventListener('wheel', (e) => {
    if (window.innerWidth < 640) return;
    const active = document.querySelector('section.slide.active');
    const now = Date.now();
    if (now - lastWheel < 700) return;

    if (Math.abs(e.deltaX) > Math.abs(e.deltaY) && Math.abs(e.deltaX) > 25) {
      lastWheel = now;
      goTo(currentSlide + (e.deltaX > 0 ? 1 : -1));
      return;
    }

    if (active && active.scrollHeight > active.clientHeight + 4) {
      const atTop = active.scrollTop <= 1;
      const atBottom = active.scrollTop + active.clientHeight >= active.scrollHeight - 2;
      if ((e.deltaY < 0 && !atTop) || (e.deltaY > 0 && !atBottom)) return;
    }

    if (Math.abs(e.deltaY) > 35) {
      lastWheel = now;
      goTo(currentSlide + (e.deltaY > 0 ? 1 : -1));
    }
  }, { passive: true });

  let touchStartX = null;
  window.addEventListener('touchstart', (e) => { touchStartX = e.touches[0]?.clientX ?? null; }, { passive: true });
  window.addEventListener('touchend', (e) => {
    if (touchStartX === null) return;
    const dx = (e.changedTouches[0]?.clientX ?? touchStartX) - touchStartX;
    touchStartX = null;
    if (Math.abs(dx) >= 50) goTo(currentSlide + (dx < 0 ? 1 : -1));
  }, { passive: true });

  window.addEventListener('hashchange', () => goTo(slugToIndex(window.location.hash)));
}

async function loadIconSprite() {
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

async function boot() {
  await loadIconSprite();
  const savedTheme = storageGet('nexgile-theme') || (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
  applyTheme(savedTheme);
  applyContrast(storageGet('nexgile-contrast', 'standard'));

  initOverlays();
  initAtmosphere();
  initPointerEffects();
  buildRail(goTo);
  bindControls();

  const onSelectBridgeDef = async (defId) => {
    const state = await loadState(defId);
    renderAllSlides(state, onSelectBridgeDef);
    goTo(currentSlide);
  };

  const state = await loadState();
  renderAllSlides(state, onSelectBridgeDef);
  goTo(slugToIndex(window.location.hash));
}

boot();
