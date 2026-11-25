import { fetchApi } from './api.js?v=5';
import { initAtmosphere, initPointerEffects } from './motion.js?v=5';
import { loadIconSprite, showToast, storageGet, storageSet } from './utils.js?v=5';

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  storageSet('nexgile-theme', theme);
}

function setAlert(msg, kind = 'err') {
  const box = document.getElementById('auth-alert');
  if (!box) return;
  if (!msg) {
    box.hidden = true;
    box.textContent = '';
    return;
  }
  box.hidden = false;
  box.className = `alert-box ${kind === 'ok' ? 'alert-ok' : 'alert-err'}`;
  box.textContent = msg;
}

function switchTab(mode) {
  const isSignup = mode === 'signup';
  const tabLogin = document.getElementById('tab-login');
  const tabSignup = document.getElementById('tab-signup');
  const formLogin = document.getElementById('form-login');
  const formSignup = document.getElementById('form-signup');

  tabLogin?.classList.toggle('active', !isSignup);
  tabSignup?.classList.toggle('active', isSignup);
  tabLogin?.setAttribute('aria-selected', String(!isSignup));
  tabSignup?.setAttribute('aria-selected', String(isSignup));

  if (formLogin) formLogin.hidden = isSignup;
  if (formSignup) formSignup.hidden = !isSignup;
  setAlert('');

  const targetHash = isSignup ? '#signup' : '#login';
  if (window.location.hash !== targetHash) {
    history.replaceState(null, '', targetHash);
  }
}

function bindPwToggle(btnId, inputId) {
  const btn = document.getElementById(btnId);
  const inp = document.getElementById(inputId);
  if (!btn || !inp) return;
  btn.addEventListener('click', () => {
    const isPw = inp.type === 'password';
    inp.type = isPw ? 'text' : 'password';
    btn.textContent = isPw ? 'Hide' : 'Show';
  });
}

function updateStrength(val) {
  const bar = document.getElementById('strength-bar');
  const lbl = document.getElementById('strength-label');
  if (!bar || !lbl) return;
  let score = 0;
  if (val.length >= 8) score += 1;
  if (/[A-Z]/.test(val) && /[a-z]/.test(val)) score += 1;
  if (/[0-9]/.test(val) || /[^A-Za-z0-9]/.test(val)) score += 1;

  bar.className = 'strength-bar';
  if (!val) {
    lbl.textContent = 'Enter at least 8 characters';
  } else if (score <= 1) {
    bar.classList.add('s-weak');
    lbl.textContent = 'Strength: Weak';
  } else if (score === 2) {
    bar.classList.add('s-fair');
    lbl.textContent = 'Strength: Fair';
  } else {
    bar.classList.add('s-strong');
    lbl.textContent = 'Strength: Strong';
  }
}

async function checkExistingSession() {
  const me = await fetchApi('/api/auth/me', { force: true });
  const activeBox = document.getElementById('active-session-box');
  const formsBox = document.getElementById('auth-forms-box');
  if (me.ok && me.data.authenticated && me.data.user) {
    const u = me.data.user;
    document.getElementById('session-user-name').textContent = `${u.full_name} · ${u.role}`;
    document.getElementById('session-user-meta').textContent = `Signed in as ${u.email}`;
    if (activeBox) activeBox.hidden = false;
    if (formsBox) formsBox.hidden = true;
  } else {
    if (activeBox) activeBox.hidden = true;
    if (formsBox) formsBox.hidden = false;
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

  document.getElementById('tab-login')?.addEventListener('click', () => switchTab('login'));
  document.getElementById('tab-signup')?.addEventListener('click', () => switchTab('signup'));
  bindPwToggle('toggle-login-pw', 'login-password');
  bindPwToggle('toggle-signup-pw', 'signup-password');

  document.getElementById('signup-password')?.addEventListener('input', (e) => {
    updateStrength(e.target.value || '');
  });

  document.getElementById('btn-auth-logout')?.addEventListener('click', async () => {
    await fetch('/api/auth/logout', { method: 'POST' });
    showToast('Signed out');
    await checkExistingSession();
  });

  document.getElementById('form-login')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const email = document.getElementById('login-email').value.trim();
    const password = document.getElementById('login-password').value;
    const btn = document.getElementById('btn-login-submit');
    if (!email || !password) {
      setAlert('Please enter both your email and password.');
      return;
    }
    btn.disabled = true;
    btn.textContent = 'Signing in…';
    try {
      const resp = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        setAlert(data.detail || 'Sign in failed.');
        return;
      }
      setAlert('Signed in! Redirecting to workbench…', 'ok');
      window.setTimeout(() => { window.location.href = '/workbench'; }, 350);
    } finally {
      btn.disabled = false;
      btn.textContent = 'Sign In to Workbench →';
    }
  });

  document.getElementById('form-signup')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const full_name = document.getElementById('signup-name').value.trim();
    const email = document.getElementById('signup-email').value.trim();
    const role = document.getElementById('signup-role').value;
    const password = document.getElementById('signup-password').value;
    const confirm = document.getElementById('signup-confirm').value;
    const btn = document.getElementById('btn-signup-submit');

    if (full_name.length < 2) { setAlert('Full name must be at least 2 characters.'); return; }
    if (!email.includes('@')) { setAlert('Enter a valid work email address.'); return; }
    if (password.length < 8) { setAlert('Password must be at least 8 characters.'); return; }
    if (password !== confirm) { setAlert('Passwords do not match.'); return; }

    btn.disabled = true;
    btn.textContent = 'Creating account…';
    try {
      const resp = await fetch('/api/auth/signup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ full_name, email, role, password }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        setAlert(data.detail || 'Could not create account.');
        return;
      }
      setAlert('Account created! Redirecting to workbench…', 'ok');
      window.setTimeout(() => { window.location.href = '/workbench'; }, 350);
    } finally {
      btn.disabled = false;
      btn.textContent = 'Create Account & Open Workbench →';
    }
  });

  const initialMode = (window.location.hash === '#signup' || window.location.pathname === '/signup') ? 'signup' : 'login';
  switchTab(initialMode);
  await checkExistingSession();
}

boot();
