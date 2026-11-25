export const SLIDE_SLUGS = [
  'hero',
  'memo',
  'paradox',
  'bridge',
  'claims',
  'onboarding',
  'price',
  'referrals',
  'decisions',
  'watch',
  'dq',
  'ledger',
  'honesty',
];

export function slugToIndex(hash) {
  const clean = (hash || '').replace(/^#\/?/, '').trim().toLowerCase();
  const idx = SLIDE_SLUGS.indexOf(clean);
  return idx >= 0 ? idx : 0;
}

export function indexToHash(idx) {
  const safe = Math.max(0, Math.min(SLIDE_SLUGS.length - 1, idx));
  return `#/${SLIDE_SLUGS[safe]}`;
}
