import { fetchApi } from './api.js';
import { initAtmosphere, initPointerEffects } from './motion.js';
import { copyCommand, loadIconSprite, storageGet, storageSet } from './utils.js';

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  storageSet('nexgile-theme', theme);
}

async function syncLandingStatus() {
  const health = await fetchApi('/api/health', { force: true });
  const chip = document.getElementById('landing-db-chip');
  const badge = document.getElementById('console-badge');
  const copy = document.getElementById('console-status-text');

  if (health.ok && health.data.db_exists) {
    if (chip) { chip.className = 'chip chip-pos'; chip.textContent = '✔ Database Ready'; }
    if (badge) { badge.className = 'chip chip-pos'; badge.textContent = '✔ Reproduced'; }
    if (copy) copy.textContent = 'Verified SQLite database outputs/results.sqlite is loaded and ready for exploration across all 13 slides.';

    const [memo, claims] = await Promise.all([fetchApi('/api/memo'), fetchApi('/api/claims-check')]);
    if (memo.ok) {
      const kRev = document.getElementById('kpi-rev');
      const kRevSub = document.getElementById('kpi-rev-sub');
      if (kRev) kRev.textContent = memo.data.pct_change || '—';
      if (kRevSub) kRevSub.textContent = `Verified (${memo.data.canonical_definition})`;
    }
    if (claims.ok && Array.isArray(claims.data.claims)) {
      const cSu = claims.data.claims[1];
      const cRet = claims.data.claims[2];
      if (cSu) {
        document.getElementById('kpi-su').textContent = cSu.our_value;
        document.getElementById('kpi-su-sub').textContent = `Verified (${cSu.status})`;
      }
      if (cRet) {
        document.getElementById('kpi-ret').textContent = cRet.our_value;
        document.getElementById('kpi-ret-sub').textContent = `Verified (${cRet.status})`;
      }
    }
  } else {
    if (chip) { chip.className = 'chip chip-warn'; chip.textContent = '◆ Awaiting dataset'; }
  }
}

async function syncAuthHeader() {
  const me = await fetchApi('/api/auth/me', { force: true });
  const loginLink = document.getElementById('landing-auth-login');
  const signupLink = document.getElementById('landing-auth-signup');
  const logoutBtn = document.getElementById('landing-logout-btn');
  if (!me.ok || !me.data.authenticated || !me.data.user) return;

  const user = me.data.user;
  if (loginLink) {
    loginLink.textContent = `${user.full_name} (${user.role})`;
    loginLink.href = '/workbench';
  }
  if (signupLink) signupLink.hidden = true;
  if (logoutBtn) {
    logoutBtn.hidden = false;
    logoutBtn.addEventListener('click', async () => {
      await fetch('/api/auth/logout', { method: 'POST' });
      window.location.reload();
    });
  }
}

async function boot() {
  await loadIconSprite();
  const savedTheme = storageGet('nexgile-theme') || (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
  applyTheme(savedTheme);

  initAtmosphere();
  initPointerEffects();

  document.getElementById('btn-theme')?.addEventListener('click', () => {
    applyTheme(document.documentElement.dataset.theme === 'light' ? 'dark' : 'light');
  });
  document.getElementById('btn-copy-cmd')?.addEventListener('click', () => copyCommand('python analysis/run_all.py'));

  await Promise.all([syncLandingStatus(), syncAuthHeader()]);
}

boot();
