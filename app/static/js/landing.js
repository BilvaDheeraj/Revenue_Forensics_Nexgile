import { fetchApi } from './api.js?v=5';
import { initAtmosphere, initPointerEffects } from './motion.js?v=5';
import { copyCommand, fmtNum, loadIconSprite, storageGet, storageSet } from './utils.js?v=5';

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  storageSet('nexgile-theme', theme);
}

function initScrollExperience() {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.documentElement.classList.add('landing-doc');
  document.body.classList.add('landing-body');

  const reveals = Array.from(document.querySelectorAll('[data-reveal]'));
  if (!reduced && 'IntersectionObserver' in window) {
    document.documentElement.classList.add('reveal-enabled');
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.1, rootMargin: '0px 0px -36px 0px' },
    );
    reveals.forEach((node) => {
      if (node.getBoundingClientRect().top < window.innerHeight * 0.95) {
        node.classList.add('is-visible');
      } else {
        io.observe(node);
      }
    });
  } else {
    reveals.forEach((node) => node.classList.add('is-visible'));
  }

  const progressBar = document.getElementById('scroll-progress');
  const backTopBtn = document.getElementById('btn-back-top');
  const sections = Array.from(document.querySelectorAll('section[id]'));
  const navLinks = Array.from(document.querySelectorAll('.nav-links .nav-link'));
  let ticking = false;

  const updateOnScroll = () => {
    ticking = false;
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    const ratio = Math.max(0, Math.min(1, window.scrollY / maxScroll));

    if (progressBar) {
      progressBar.style.transform = `scaleX(${ratio.toFixed(4)})`;
    }
    if (!reduced) {
      document.documentElement.style.setProperty('--grid-shift', `${(-window.scrollY * 0.08).toFixed(1)}px`);
    }
    if (backTopBtn) {
      backTopBtn.hidden = window.scrollY < 320;
    }

    let currentId = sections[0]?.id || 'overview';
    for (const sec of sections) {
      if (sec.getBoundingClientRect().top <= 160) {
        currentId = sec.id;
      }
    }
    navLinks.forEach((link) => {
      link.classList.toggle('active', link.dataset.sec === currentId);
    });
  };

  window.addEventListener('scroll', () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(updateOnScroll);
  }, { passive: true });

  backTopBtn?.addEventListener('click', () => {
    window.scrollTo({ top: 0, behavior: reduced ? 'auto' : 'smooth' });
  });

  updateOnScroll();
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
      const pct = Number(memo.data.pct_change);
      if (kRev) kRev.textContent = Number.isFinite(pct) ? `${pct > 0 ? '+' : ''}${fmtNum(pct, 1)}%` : '—';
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

  initScrollExperience();
  initAtmosphere();
  initPointerEffects();

  document.getElementById('btn-theme')?.addEventListener('click', () => {
    applyTheme(document.documentElement.dataset.theme === 'light' ? 'dark' : 'light');
  });
  document.getElementById('btn-copy-cmd')?.addEventListener('click', () => copyCommand('python analysis/run_all.py'));

  await Promise.all([syncLandingStatus(), syncAuthHeader()]);
}

boot();
