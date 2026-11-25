const tipEl = () => document.getElementById('floating-tooltip');

export function showTooltip(x, y, lines) {
  const tip = tipEl();
  if (!tip) return;
  tip.textContent = '';
  lines.forEach((line, idx) => {
    const p = document.createElement('div');
    p.className = idx === 0 ? 'mono' : 'secondary';
    p.textContent = line;
    tip.appendChild(p);
  });
  tip.hidden = false;

  const rect = tip.getBoundingClientRect();
  const pad = 14;
  let left = x + pad;
  let top = y + pad;
  if (left + rect.width > window.innerWidth - 12) {
    left = Math.max(12, x - rect.width - pad);
  }
  if (top + rect.height > window.innerHeight - 12) {
    top = Math.max(12, y - rect.height - pad);
  }
  tip.style.left = `${left}px`;
  tip.style.top = `${top}px`;
}

export function hideTooltip() {
  const tip = tipEl();
  if (tip) tip.hidden = true;
}
