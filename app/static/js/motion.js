const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export function initAtmosphere() {
  const canvas = document.getElementById('constellation-canvas');
  if (!canvas || reducedMotion()) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const nodes = [];
  const count = 46;
  let rafId = null;

  function resize() {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  }
  resize();
  window.addEventListener('resize', resize);

  for (let i = 0; i < count; i++) {
    nodes.push({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      vx: (Math.random() - 0.5) * 0.25,
      vy: (Math.random() - 0.5) * 0.25,
    });
  }

  function step() {
    if (document.hidden || reducedMotion()) {
      rafId = null;
      return;
    }
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (let i = 0; i < count; i++) {
      const a = nodes[i];
      a.x = (a.x + a.vx + canvas.width) % canvas.width;
      a.y = (a.y + a.vy + canvas.height) % canvas.height;
      ctx.fillStyle = 'rgba(34, 211, 238, 0.35)';
      ctx.beginPath();
      ctx.arc(a.x, a.y, 1.5, 0, Math.PI * 2);
      ctx.fill();

      for (let j = i + 1; j < count; j++) {
        const b = nodes[j];
        const dx = a.x - b.x;
        const dy = a.y - b.y;
        const d2 = dx * dx + dy * dy;
        if (d2 < 19000) {
          ctx.strokeStyle = `rgba(139, 92, 246, ${(1 - d2 / 19000) * 0.14})`;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(a.x, a.y);
          ctx.lineTo(b.x, b.y);
          ctx.stroke();
        }
      }
    }
    rafId = requestAnimationFrame(step);
  }

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && !rafId && !reducedMotion()) {
      rafId = requestAnimationFrame(step);
    }
  });
  rafId = requestAnimationFrame(step);
}

export function initPointerEffects() {
  if (reducedMotion()) return;
  let scheduled = false;
  let lastEvt = null;

  document.addEventListener('pointermove', (e) => {
    lastEvt = e;
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => {
      scheduled = false;
      if (!lastEvt) return;
      document.documentElement.style.setProperty('--pointer-x', `${lastEvt.clientX}px`);
      document.documentElement.style.setProperty('--pointer-y', `${lastEvt.clientY}px`);

      const card = lastEvt.target instanceof Element ? lastEvt.target.closest('.tilt-card') : null;
      if (card) {
        const r = card.getBoundingClientRect();
        const px = (lastEvt.clientX - r.left) / Math.max(r.width, 1) - 0.5;
        const py = (lastEvt.clientY - r.top) / Math.max(r.height, 1) - 0.5;
        card.style.setProperty('--rx', `${(-py * 3.5).toFixed(2)}deg`);
        card.style.setProperty('--ry', `${(px * 3.5).toFixed(2)}deg`);
      }
    });
  }, { passive: true });

  document.addEventListener('pointerout', (e) => {
    const card = e.target instanceof Element ? e.target.closest('.tilt-card') : null;
    if (card) {
      card.style.setProperty('--rx', '0deg');
      card.style.setProperty('--ry', '0deg');
    }
  });
}

export function animateCount(el, target, formatter, duration = 900) {
  if (!el || target === null || target === undefined || Number.isNaN(Number(target))) return;
  const end = Number(target);
  if (reducedMotion()) {
    el.textContent = formatter(end);
    return;
  }
  const t0 = performance.now();
  function frame(now) {
    const p = Math.min(1, (now - t0) / duration);
    const eased = 1 - Math.pow(1 - p, 3);
    el.textContent = formatter(end * eased);
    if (p < 1) requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}
