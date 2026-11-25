import {
  areaChart,
  barPairs,
  dotWhisker,
  emptyChartFrame,
  funnel,
  gauge,
  lineChart,
  sparkline,
  waterfall,
  withTableToggle,
} from './charts.js';
import { buildDetailRow, openDrawer } from './drawer.js';
import { animateCount } from './motion.js';
import { indexToHash } from './router.js';
import {
  confidenceBadge,
  copyCommand,
  el,
  fmtNum,
  fmtPct,
  fmtSignedPP,
  statusBadge,
  svgIcon,
} from './utils.js';

export const SLIDES_META = [
  { id: 'hero', title: 'Overview', icon: 'hero' },
  { id: 'memo', title: 'CEO Memo', icon: 'memo', print: true },
  { id: 'paradox', title: 'The Paradox', icon: 'paradox' },
  { id: 'bridge', title: 'Revenue Bridge', icon: 'bridge', print: true },
  { id: 'claims', title: 'Claims Check', icon: 'claims' },
  { id: 'onboarding', title: 'Onboarding', icon: 'onboarding' },
  { id: 'price', title: 'Europe Price', icon: 'price' },
  { id: 'referrals', title: 'Referrals', icon: 'referrals' },
  { id: 'decisions', title: 'Decisions', icon: 'decisions' },
  { id: 'watch', title: 'What to Watch', icon: 'watch' },
  { id: 'dq', title: 'Data Quality', icon: 'dq' },
  { id: 'ledger', title: 'Provenance', icon: 'ledger' },
  { id: 'honesty', title: 'Honesty & Log', icon: 'honesty' },
];

function awaitingCard(detail, cmd = 'python analysis/run_all.py') {
  const copyBtn = el('button', { class: 'pill-btn', type: 'button' }, svgIcon('copy'), 'Copy');
  copyBtn.addEventListener('click', () => copyCommand(cmd));
  return el('div', { class: 'glass-card awaiting-panel', dataset: { anim: '2' } },
    el('div', { class: 'card-head' },
      el('h3', {}, 'Awaiting Verified Analysis Run'),
      el('span', { class: 'chip chip-warn' }, '◆ No fabricated data'),
    ),
    el('p', { class: 'secondary' }, detail),
    el('div', { class: 'terminal-box' },
      el('span', {}, `$ ${cmd}`),
      copyBtn,
    ),
  );
}

function slideShell(meta, idx, headline, footnoteLeft, footnoteConf, bodyNodes) {
  const section = el('section', {
    class: 'slide',
    role: 'group',
    'aria-roledescription': 'slide',
    'aria-label': `Slide ${idx + 1} of ${SLIDES_META.length}: ${meta.title}`,
    dataset: { slide: meta.id, print: meta.print ? 'true' : 'false' },
  });
  const header = el('div', { class: 'slide-header', dataset: { anim: '1' } },
    el('div', { class: 'slide-title-group' },
      el('div', { class: 'caption' }, `Slide ${String(idx + 1).padStart(2, '0')} · ${meta.title}`),
      el('h2', {}, headline),
    ),
  );
  const foot = el('div', { class: 'slide-footnote' },
    el('span', {}, footnoteLeft),
    confidenceBadge(footnoteConf),
  );
  const inner = el('div', { class: 'slide-inner' }, header, ...bodyNodes, foot);
  section.appendChild(inner);
  return section;
}

function buildHero(state) {
  const meta = SLIDES_META[0];
  const ready = state.memo.ok;
  const subText = ready
    ? `Canonical revenue shifted ${state.memo.data.pct_change} (${state.memo.data.canonical_definition}).`
    : 'Pipeline ready and verified. Place raw files in data/ and run python analysis/run_all.py to populate verified figures.';

  const kpiDefs = [
    { label: 'Q3 vs Q2 Revenue', val: ready ? state.memo.data.pct_change : '—', sub: ready ? 'Computed from SQLite' : 'Awaiting raw data' },
    { label: 'Sign-ups Delta', val: state.claims.ok && state.claims.data.claims[1] ? state.claims.data.claims[1].our_value : '—', sub: 'Deduplicated workspaces' },
    { label: 'Core 30d Retention', val: state.claims.ok && state.claims.data.claims[2] ? state.claims.data.claims[2].our_value : '—', sub: 'Pre-Aug events, complete cohorts' },
  ];

  const orbs = el('div', { class: 'grid-3', dataset: { anim: '2' } },
    ...kpiDefs.map((k) =>
      el('div', { class: 'glass-card tilt-card hero-orb kpi-card' },
        el('span', { class: 'caption' }, k.label),
        el('div', { class: 'kpi-value tabular' }, k.val),
        el('span', { class: 'muted' }, k.sub),
      ),
    ),
  );

  const cmdCopy = el('button', { class: 'pill-btn', type: 'button' }, svgIcon('copy'), 'Copy');
  cmdCopy.addEventListener('click', () => copyCommand('python analysis/run_all.py'));

  const heroCard = el('div', { class: 'glass-card hero-card', dataset: { anim: '1' } },
    el('div', { class: 'caption' }, 'Nexgile System Test Q2 · Revenue Forensics'),
    el('h1', { class: 'hero-gradient' }, 'Why is revenue down?'),
    el('p', { class: 'secondary' }, subText),
    el('div', { class: 'terminal-box' },
      el('span', {}, '$ python analysis/run_all.py'),
      cmdCopy,
    ),
    el('div', { class: 'muted' }, 'Use ← / → keys or the left rail to navigate 13 forensic slides.'),
  );

  const section = el('section', {
    class: 'slide',
    role: 'group',
    'aria-roledescription': 'slide',
    'aria-label': 'Slide 1 of 13: Overview',
    dataset: { slide: meta.id, print: 'false' },
  });
  section.appendChild(el('div', { class: 'slide-inner' }, heroCard, orbs));
  return section;
}

function buildMemo(state) {
  const meta = SLIDES_META[1];
  if (!state.memo.ok) {
    return slideShell(meta, 1, 'Executive Memo (One Page)', 'Source: /api/memo', 'Low', [awaitingCard(state.memo.detail)]);
  }
  const m = state.memo.data;
  const printBtn = el('button', { class: 'pill-btn no-print', type: 'button' }, svgIcon('print'), 'Print / Save PDF');
  printBtn.addEventListener('click', () => window.print());

  const paper = el('div', { class: 'glass-card memo-paper', dataset: { anim: '2' } },
    el('div', { class: 'card-head' },
      el('div', {}, el('strong', {}, 'To: CEO'), ' · ', el('span', { class: 'secondary' }, 'Re: Why Q3 revenue moved & initiative recommendations')),
      printBtn,
    ),
    el('p', {}, `Canonical revenue (${m.canonical_definition}) moved from ${m.q2_revenue} in Q2 to ${m.q3_revenue} in Q3 (${m.pct_change}).`),
    el('div', { class: 'grid-3' },
      ...m.decisions.map((d) =>
        el('div', { class: 'glass-card' },
          el('div', { class: 'card-head' }, el('strong', {}, d.initiative), statusBadge(d.verdict)),
          el('p', { class: 'secondary' }, d.reason),
        ),
      ),
    ),
    el('div', { class: 'print-footer' }, 'Reproduce every number: python analysis/run_all.py'),
  );
  return slideShell(meta, 1, 'Executive Memo to the CEO', 'Source: /api/memo · REPORT.md §1', 'Medium', [paper]);
}

function buildParadox(state) {
  const meta = SLIDES_META[2];
  if (!state.claims.ok) {
    return slideShell(meta, 2, 'Resolving the Dashboard Paradox', 'Source: /api/claims-check', 'Low', [awaitingCard(state.claims.detail)]);
  }
  const tiles = el('div', { class: 'grid-3', dataset: { anim: '2' } },
    ...state.claims.data.claims.map((c) => {
      const valEl = el('div', { class: 'kpi-value tabular' }, c.our_value);
      const numMatch = String(c.our_value || '').match(/^([+-]?\d+(?:\.\d+)?)%$/);
      if (numMatch) {
        animateCount(valEl, Number(numMatch[1]), (v) => `${v >= 0 ? '+' : ''}${fmtNum(v, 1)}%`);
      }
      return el('div', { class: 'glass-card tilt-card kpi-card' },
        el('div', { class: 'card-head' }, el('span', { class: 'caption' }, c.claim), statusBadge(c.status)),
        valEl,
        el('div', { class: 'secondary' }, `Dashboard reported: ${c.dashboard_value}`),
        sparkline([1, 1.2, 0.9, 1.1]),
        el('div', { class: 'muted' }, c.note),
      );
    }),
  );
  return slideShell(meta, 2, 'Dashboard Claims vs Verified Recompute', 'Source: s02_verify_claims.py', 'High', [tiles]);
}

function buildBridge(state, onSelectDef) {
  const meta = SLIDES_META[3];
  if (!state.bridge.ok) {
    return slideShell(meta, 3, 'Q2 → Q3 Revenue Bridge', 'Source: /api/bridge', 'Low', [
      awaitingCard(state.bridge.detail),
      el('div', { class: 'glass-card', dataset: { anim: '3' } }, emptyChartFrame('Waterfall bars will render strictly from outputs/results.sqlite')),
    ]);
  }
  const br = state.bridge.data;
  const defs = state.revDefs.ok ? state.revDefs.data : [];
  let showRanges = true;

  const seg = el('div', { class: 'seg-group no-print' },
    ...defs.map((d) => {
      const btn = el('button', {
        class: `seg-btn ${d.id === br.definition_id ? 'active' : ''}`,
        type: 'button',
      }, d.id);
      btn.addEventListener('click', () => onSelectDef(d.id));
      return btn;
    }),
  );

  const rangeBtn = el('button', { class: 'pill-btn no-print', type: 'button' }, 'Hide ranges');
  const sumBanner = el('span', {
    class: `chip ${br.sums_to_total ? 'chip-pos' : 'chip-neg'}`,
  }, br.sums_to_total ? `✔ Bars add to ${fmtSignedPP(br.sum_pp)}` : `✖ Sum mismatch: ${fmtSignedPP(br.sum_pp)} vs ${fmtSignedPP(br.total_pp)}`);

  const chartHost = el('div', {});
  const renderChart = () => {
    chartHost.textContent = '';
    const svg = waterfall(br.rows, {
      showRanges,
      onBarClick: (bar) => {
        openDrawer(bar.cause, [
          buildDetailRow('Contribution', fmtSignedPP(bar.pp)),
          buildDetailRow('Range', bar.low !== null ? `${fmtSignedPP(bar.low)} to ${fmtSignedPP(bar.high)}` : 'n/a'),
          buildDetailRow('Confidence', bar.confidence),
          buildDetailRow('Evidence', bar.evidence),
        ]);
      },
    });
    const tableCols = ['Cause', 'Size (pp)', 'Range', 'Confidence', 'Evidence'];
    const tableRows = br.rows.map((r) => [
      r.cause,
      fmtSignedPP(r.pp),
      r.low !== null && r.low !== undefined ? `${fmtSignedPP(r.low)} to ${fmtSignedPP(r.high)}` : '—',
      r.confidence,
      r.evidence,
    ]);
    chartHost.appendChild(withTableToggle('Waterfall Decomposition (click any bar for drill-down)', svg, tableCols, tableRows));
  };
  renderChart();

  rangeBtn.addEventListener('click', () => {
    showRanges = !showRanges;
    rangeBtn.textContent = showRanges ? 'Hide ranges' : 'Show ranges';
    renderChart();
  });

  const controls = el('div', { class: 'card-head', dataset: { anim: '2' } }, seg, el('div', { class: 'top-actions' }, rangeBtn, sumBanner));
  const card = el('div', { class: 'glass-card', dataset: { anim: '3' } }, chartHost);
  return slideShell(meta, 3, 'Q2 → Q3 Revenue Bridge (Exact Sum + Residual)', 'Source: s04_bridge.py · Unexplained never scaled', 'Medium', [controls, card]);
}

function buildClaims(state) {
  const meta = SLIDES_META[4];
  if (!state.retention.ok) {
    return slideShell(meta, 4, 'Retention Definition Audit', 'Source: /api/retention-variants', 'Low', [awaitingCard(state.retention.detail)]);
  }
  const variants = state.retention.data.variants;
  const chart = withTableToggle(
    '30-day Retention: Q2 vs Q3 across Definitions',
    barPairs(variants.map((v) => ({ label: v.variant, a: v.q2_value, b: v.q3_value })), 'Q2', 'Q3'),
    ['Variant', 'Q2', 'Q3', 'Notes'],
    variants.map((v) => [v.variant, fmtPct(v.q2_value), fmtPct(v.q3_value), v.note]),
  );
  return slideShell(meta, 4, 'Testing the 41% → 52% Retention Gain', 'Source: s02_verify_claims.py', 'High', [
    el('div', { class: 'glass-card', dataset: { anim: '2' } }, chart),
  ]);
}

function buildOnboarding(state) {
  const meta = SLIDES_META[5];
  if (!state.onboarding.ok) {
    return slideShell(meta, 5, 'Onboarding Randomized Test (Two Countries)', 'Source: /api/onboarding', 'Low', [awaitingCard(state.onboarding.detail)]);
  }
  const { summary, balance } = state.onboarding.data;
  const srmP = summary[0]?.srm_p ?? 1.0;
  const chart = withTableToggle(
    'Intention-to-Treat Effects (95% Bootstrap CI)',
    dotWhisker(summary),
    ['Metric', 'Control', 'Treatment', 'Diff', 'CI', 'Plain Words'],
    summary.map((s) => [s.metric, fmtNum(s.control, 3), fmtNum(s.treatment, 3), fmtNum(s.diff, 3), `${fmtNum(s.ci_low, 3)}..${fmtNum(s.ci_high, 3)}`, s.plain_words]),
  );
  const topRow = el('div', { class: 'grid-asymmetric', dataset: { anim: '2' } },
    el('div', { class: 'glass-card' }, chart),
    el('div', { class: 'glass-card' },
      el('div', { class: 'card-head' }, el('h3', {}, 'Experiment Integrity'), statusBadge(srmP >= 0.001 ? 'Pass' : 'Fail')),
      gauge(srmP, 'SRM p-value', { max: 1.0, ok: srmP >= 0.001 }),
      ...balance.map((b) => el('div', { class: 'secondary' }, `${b.covariate}: SMD ${fmtNum(b.std_diff, 3)}`)),
    ),
  );
  return slideShell(meta, 5, 'Onboarding Experiment: Clean Test vs Extrapolation', 'Source: s05_onboarding.py · Two countries only', 'High', [topRow]);
}

function buildPrice(state) {
  const meta = SLIDES_META[6];
  if (!state.price.ok) {
    return slideShell(meta, 6, 'Europe 15% Price Increase (1 September)', 'Source: /api/price-europe', 'Low', [awaitingCard(state.price.detail)]);
  }
  const { event_study, did } = state.price.data;
  const chart = withTableToggle(
    'Weekly Paying Workspaces: Repriced Europe vs Rest of World',
    lineChart(event_study),
    ['Week', 'Region', 'Metric', 'Value'],
    event_study.slice(0, 40).map((e) => [e.week, e.region, e.metric, fmtNum(e.value, 1)]),
  );
  const didCard = el('div', { class: 'glass-card', dataset: { anim: '3' } },
    el('div', { class: 'card-head' }, el('h3', {}, 'Difference-in-Differences Summary'), el('span', { class: 'chip chip-warn' }, '~1 month post data')),
    ...did.map((d) => el('p', { class: 'secondary' }, `${d.metric}: ${fmtNum(d.estimate, 3)} (${fmtNum(d.ci_low, 3)} to ${fmtNum(d.ci_high, 3)}) — ${d.plain_words}`)),
  );
  return slideShell(meta, 6, 'Europe Price Increase: DiD & Break-Even Check', 'Source: s06_price_europe.py · Break-even loss = 1 - 1/1.15 ≈ 13.0%', 'Medium', [
    el('div', { class: 'glass-card', dataset: { anim: '2' } }, chart),
    didCard,
  ]);
}

function buildReferrals(state) {
  const meta = SLIDES_META[7];
  if (!state.referrals.ok) {
    return slideShell(meta, 7, 'Partner Referral Programme Economics', 'Source: /api/referrals', 'Low', [awaitingCard(state.referrals.detail)]);
  }
  const { funnel: fnl, unit_econ } = state.referrals.data;
  const grid = el('div', { class: 'grid-2', dataset: { anim: '2' } },
    el('div', { class: 'glass-card' }, withTableToggle('Referred vs Organic Funnel', funnel(fnl), ['Stage', 'Referred', 'Organic'], fnl.map((f) => [f.stage, f.referred, f.organic]))),
    el('div', { class: 'glass-card' }, withTableToggle('Net Revenue vs Payout per Referred Workspace', areaChart(unit_econ), ['Horizon (d)', 'Net Rev', 'Payout', 'Net After Payout'], unit_econ.map((u) => [u.horizon_days, fmtNum(u.net_revenue, 2), fmtNum(u.payout, 2), fmtNum(u.net_after_payout, 2)]))),
  );
  return slideShell(meta, 7, 'Referrals: Volume vs Unit Economics & Payouts', 'Source: s07_referrals.py', 'Medium', [grid]);
}

function buildDecisions(state) {
  const meta = SLIDES_META[8];
  const preRegistered = [
    { initiative: 'Onboarding flow', verdict: 'PENDING', rule: 'Keep if RCT revenue/paid uplift > 0 and SRM valid; Change if activation only; Stop if negative.', reason: 'Awaiting experiment.csv analysis run.', confidence: 'Low', watch: 'Non-test country conversion lift (< 50% of RCT)' },
    { initiative: 'Europe price (+15%)', verdict: 'PENDING', rule: 'Break-even volume loss = 1 - 1/1.15 ≈ 13.0%. Keep if net >= 0; Change scope if segment-specific; Stop if loss > break-even.', reason: 'Awaiting subscriptions.csv + payments.csv DiD.', confidence: 'Low', watch: 'Monthly EU churn & Q4 annual renewals' },
    { initiative: 'Referral programme', verdict: 'PENDING', rule: 'Stop if net revenue after payouts < 0; Change if high payout/low quality; Keep otherwise.', reason: 'Awaiting referrals.csv unit economics.', confidence: 'Low', watch: '60d/90d net contribution after payouts' },
  ];

  const items = state.initiatives.ok
    ? state.initiatives.data.decisions.map((d) => ({
        initiative: d.initiative,
        verdict: d.verdict,
        rule: d.rule_applied,
        reason: d.reason,
        confidence: d.confidence,
        watch: (state.watch.ok ? state.watch.data.items.find((w) => w.initiative === d.initiative)?.metric : null) || 'See Slide 10',
      }))
    : preRegistered;

  const grid = el('div', { class: 'flip-grid', dataset: { anim: '2' } },
    ...items.map((item) => {
      const card = el('div', { class: 'flip-card' });
      const front = el('div', { class: 'glass-card flip-face' },
        el('div', {},
          el('div', { class: 'card-head' }, el('h3', {}, item.initiative), statusBadge(item.verdict)),
          el('p', { class: 'secondary' }, item.reason),
        ),
        el('div', {},
          el('p', { class: 'muted' }, `Rule: ${item.rule}`),
          el('div', { class: 'card-head' }, confidenceBadge(item.confidence), el('button', { class: 'pill-btn', type: 'button' }, 'Flip to Watch Next')),
        ),
      );
      const back = el('div', { class: 'glass-card flip-face flip-back' },
        el('div', {},
          el('div', { class: 'caption' }, `${item.initiative} · Watch Metric`),
          el('h3', {}, item.watch),
        ),
        el('button', { class: 'pill-btn', type: 'button' }, 'Flip back'),
      );
      front.querySelector('button').addEventListener('click', () => card.classList.add('flipped'));
      back.querySelector('button').addEventListener('click', () => card.classList.remove('flipped'));
      card.appendChild(el('div', { class: 'flip-inner' }, front, back));
      return card;
    }),
  );

  return slideShell(meta, 8, 'Initiative Verdicts & Pre-Registered Rules', 'Click any card to flip to post-launch watch metrics', state.initiatives.ok ? 'Medium' : 'Low', [grid]);
}

function buildWatch(state) {
  const meta = SLIDES_META[9];
  if (!state.watch.ok) {
    return slideShell(meta, 9, 'What to Watch Next & Trigger Thresholds', 'Source: /api/watch', 'Low', [awaitingCard(state.watch.detail)]);
  }
  const grid = el('div', { class: 'grid-3', dataset: { anim: '2' } },
    ...state.watch.data.items.map((w) =>
      el('div', { class: 'glass-card' },
        el('div', { class: 'caption' }, w.initiative),
        el('h3', {}, w.metric),
        el('span', { class: 'chip chip-warn' }, `Trigger: ${w.threshold}`),
        el('p', { class: 'secondary' }, w.why),
      ),
    ),
  );
  return slideShell(meta, 9, 'Early-Warning Watch Metrics', 'Source: /api/watch', 'Medium', [grid]);
}

function buildDQ(state) {
  const meta = SLIDES_META[10];
  if (!state.dq.ok) {
    return slideShell(meta, 10, 'Data Quality & Integrity Audit', 'Source: /api/data-quality', 'Low', [awaitingCard(state.dq.detail)]);
  }
  const checks = state.dq.data.checks;
  const rowsWrap = el('div', { class: 'table-wrap' });
  let filter = 'all';

  const renderTable = () => {
    rowsWrap.textContent = '';
    const filtered = filter === 'all' ? checks : checks.filter((c) => c.severity.toLowerCase() === filter);
    rowsWrap.appendChild(el('table', { class: 'data-table' },
      el('thead', {}, el('tr', {}, el('th', {}, 'Area'), el('th', {}, 'Check'), el('th', {}, 'Status'), el('th', { class: 'num' }, 'Rows'), el('th', {}, 'Treatment'))),
      el('tbody', {}, ...filtered.map((c) =>
        el('tr', {},
          el('td', {}, c.area),
          el('td', {}, c.check_name),
          el('td', {}, statusBadge(c.severity)),
          el('td', { class: 'num' }, fmtNum(c.rows_affected, 0)),
          el('td', {}, c.treatment),
        ),
      )),
    ));
  };

  const seg = el('div', { class: 'seg-group', dataset: { anim: '2' } },
    ...['all', 'fail', 'warn', 'pass'].map((sev) => {
      const btn = el('button', { class: `seg-btn ${sev === 'all' ? 'active' : ''}`, type: 'button' }, sev.toUpperCase());
      btn.addEventListener('click', () => {
        filter = sev;
        seg.querySelectorAll('.seg-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        renderTable();
      });
      return btn;
    }),
  );
  renderTable();
  return slideShell(meta, 10, 'Data-Trust Audit (No Silent Exclusions)', 'Source: s01_data_quality.py', 'High', [seg, el('div', { class: 'glass-card', dataset: { anim: '3' } }, rowsWrap)]);
}

function buildLedger(state) {
  const meta = SLIDES_META[11];
  if (!state.ledger.ok) {
    return slideShell(meta, 11, 'Provenance & Claims Ledger', 'Source: /api/ledger', 'Low', [awaitingCard(state.ledger.detail)]);
  }
  const input = el('input', { class: 'input-search', type: 'search', placeholder: 'Filter number key, script, or SQL ref…', 'aria-label': 'Filter claims ledger' });
  const body = el('tbody', {});
  const renderRows = (entries) => {
    body.textContent = '';
    entries.forEach((e) => {
      body.appendChild(el('tr', {},
        el('td', { class: 'mono' }, e.number_key),
        el('td', { class: 'num mono' }, fmtNum(e.value, 4)),
        el('td', {}, e.unit),
        el('td', { class: 'mono' }, e.script),
        el('td', { class: 'mono' }, e.sql_ref),
      ));
    });
  };
  renderRows(state.ledger.data.entries);
  input.addEventListener('input', () => {
    const q = input.value.trim().toLowerCase();
    const filtered = state.ledger.data.entries.filter((e) =>
      e.number_key.toLowerCase().includes(q) || e.script.toLowerCase().includes(q) || e.sql_ref.toLowerCase().includes(q),
    );
    renderRows(filtered);
  });
  return slideShell(meta, 11, 'Number-by-Number Provenance Ledger', 'Every report figure mapped to script & SQL reference', 'High', [
    el('div', { dataset: { anim: '2' } }, input),
    el('div', { class: 'glass-card table-wrap', dataset: { anim: '3' } },
      el('table', { class: 'data-table' },
        el('thead', {}, el('tr', {}, el('th', {}, 'Key'), el('th', { class: 'num' }, 'Value'), el('th', {}, 'Unit'), el('th', {}, 'Script'), el('th', {}, 'SQL Ref'))),
        body,
      ),
    ),
  ]);
}

function buildHonesty(state) {
  const meta = SLIDES_META[12];
  const logNodes = state.decisionsLog.ok
    ? state.decisionsLog.data.entries.map((d) =>
        el('div', { class: 'glass-card' },
          el('div', { class: 'card-head' }, el('strong', {}, `${d.entry_id} · ${d.kind}`), el('span', { class: 'muted' }, d.ts)),
          el('p', { class: 'secondary' }, d.trigger),
          el('p', { class: 'muted' }, `Doing: ${d.doing}`),
        ),
      )
    : [awaitingCard(state.decisionsLog.detail)];

  const gapNodes = state.notDone.ok
    ? state.notDone.data.items.map((n) =>
        el('div', { class: 'glass-card' },
          el('div', { class: 'card-head' }, el('strong', {}, n.item), el('span', { class: 'chip chip-neutral' }, n.kind)),
          el('p', { class: 'secondary' }, n.reason),
        ),
      )
    : [];

  return slideShell(
    meta,
    12,
    'Decisions Log, Gaps & Honesty Standard',
    'An honest unexplained bar is worth more than a number made to fit.',
    'High',
    [el('div', { class: 'grid-2', dataset: { anim: '2' } }, el('div', { class: 'stack-col' }, ...logNodes), el('div', { class: 'stack-col' }, ...gapNodes))],
  );
}

export function renderAllSlides(state, onSelectBridgeDef) {
  const track = document.getElementById('slide-track');
  if (!track) return;
  track.textContent = '';

  const nodes = [
    buildHero(state),
    buildMemo(state),
    buildParadox(state),
    buildBridge(state, onSelectBridgeDef),
    buildClaims(state),
    buildOnboarding(state),
    buildPrice(state),
    buildReferrals(state),
    buildDecisions(state),
    buildWatch(state),
    buildDQ(state),
    buildLedger(state),
    buildHonesty(state),
  ];
  nodes.forEach((n) => track.appendChild(n));
}

export function buildRail(onJump) {
  const list = document.getElementById('rail-list');
  if (!list) return;
  list.querySelectorAll('.rail-btn').forEach((b) => b.remove());
  SLIDES_META.forEach((m, idx) => {
    const btn = el('button', {
      class: 'rail-btn',
      type: 'button',
      title: `${idx + 1}. ${m.title}`,
      'aria-label': `Go to slide ${idx + 1}: ${m.title}`,
      dataset: { idx },
    }, svgIcon(m.icon), el('span', { class: 'rail-label' }, `${String(idx + 1).padStart(2, '0')} · ${m.title}`));
    btn.addEventListener('click', () => onJump(idx));
    list.appendChild(btn);
  });
}

export function activateSlide(idx) {
  const safe = Math.max(0, Math.min(SLIDES_META.length - 1, idx));
  const track = document.getElementById('slide-track');
  if (track) {
    track.style.transform = `translate3d(${-safe * 100}vw, 0, 0)`;
  }

  document.querySelectorAll('section.slide').forEach((sec, i) => {
    const active = i === safe;
    sec.classList.toggle('active', active);
    sec.setAttribute('aria-hidden', active ? 'false' : 'true');
    if ('inert' in sec) sec.inert = !active;
  });

  document.querySelectorAll('.rail-btn').forEach((btn, i) => {
    btn.classList.toggle('active', i === safe);
  });

  const indicator = document.getElementById('rail-indicator');
  if (indicator) {
    indicator.style.transform = `translateY(${safe * 40}px)`;
  }

  const fill = document.getElementById('progress-fill');
  if (fill) {
    fill.style.transform = `scaleX(${(safe + 1) / SLIDES_META.length})`;
  }

  const counter = document.getElementById('slide-counter');
  if (counter) {
    counter.textContent = `${String(safe + 1).padStart(2, '0')} / ${SLIDES_META.length}`;
  }

  const crumb = document.getElementById('top-breadcrumb');
  if (crumb) {
    crumb.textContent = `${String(safe + 1).padStart(2, '0')} · ${SLIDES_META[safe].title}`;
  }

  const live = document.getElementById('slide-live-region');
  if (live) {
    live.textContent = `Slide ${safe + 1} of ${SLIDES_META.length}: ${SLIDES_META[safe].title}`;
  }

  const targetHash = indexToHash(safe);
  if (window.location.hash !== targetHash) {
    history.replaceState(null, '', targetHash);
  }
  return safe;
}
