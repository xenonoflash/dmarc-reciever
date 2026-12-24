/* DMARC receiver: дашборд-графики + мелкая интерактивность. Тема следует data-theme. */
'use strict';

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function chartColors() {
  return { pass: cssVar('--green'), fail: cssVar('--red'), accent: cssVar('--accent'),
           muted: cssVar('--muted'), border: cssVar('--border'),
           amber: cssVar('--amber'), purple: '#a371f7', cyan: '#39c5cf' };
}

function baseOpts() {
  const c = chartColors();
  return {
    responsive: true, maintainAspectRatio: false,
    plugins: { legend: { labels: { color: c.muted, boxWidth: 12 } } },
    scales: {
      x: { ticks: { color: c.muted, maxRotation: 0 }, grid: { color: c.border, drawTicks: false } },
      y: { ticks: { color: c.muted }, grid: { color: c.border, drawTicks: false }, beginAtZero: true },
    },
  };
}

let charts = [];

function drawAll(data) {
  const c = chartColors();
  const mk = (id, cfg) => {
    const el = document.getElementById(id);
    if (el) charts.push(new Chart(el, cfg));
  };
  const bar = (labels, ds) => ({ type: 'bar', data: { labels, datasets: ds }, options: baseOpts() });
  const line = (labels, ds) => ({ type: 'line', data: { labels, datasets: ds }, options: baseOpts() });
  const pie = (labels, values, colors) => ({
    type: 'doughnut',
    data: { labels, datasets: [{ data: values, backgroundColor: colors, borderWidth: 0 }] },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right', labels: { color: c.muted, boxWidth: 12 } } } },
  });

  if (data.daily) mk('c-daily', bar(data.daily.labels, [
    { label: 'pass', data: data.daily.pass, backgroundColor: c.pass, stack: 's' },
    { label: 'fail', data: data.daily.fail, backgroundColor: c.fail, stack: 's' },
  ]));
  if (data.failtypes) mk('c-failtypes', pie(data.failtypes.labels, data.failtypes.values,
    [c.fail, c.amber, c.cyan]));
  if (data.orgs) mk('c-orgs', pie(data.orgs.labels, data.orgs.values,
    [c.accent, c.pass, c.amber, c.purple, c.cyan, c.fail, '#e3b341', '#58a6ff']));
  if (data.topips) mk('c-topips', { type: 'bar', data: { labels: data.topips.labels,
    datasets: [{ data: data.topips.values, backgroundColor: c.accent }] },
    options: { ...baseOpts(), indexAxis: 'y' } });
  if (data.hourly) mk('c-hourly', line(data.hourly.labels.map(h => h + ':00'),
    [{ data: data.hourly.values, borderColor: c.accent, backgroundColor: c.accent + '55',
       fill: true, tension: .3, pointRadius: 1 }]));
  if (data.disp) mk('c-disp', pie(data.disp.labels, data.disp.values, [c.pass, c.amber, c.fail]));
  if (data.policy) mk('c-policy', pie(data.policy.labels, data.policy.values, [c.muted, c.amber, c.fail]));
  if (data.align) mk('c-align', bar(data.align.labels,
    [{ data: data.align.values, backgroundColor: [c.accent, c.purple, c.pass, c.fail] }]));
  if (data.newsrc) mk('c-newsrc', line(data.newsrc.labels,
    [{ data: data.newsrc.values, borderColor: c.amber, backgroundColor: c.amber + '55',
       fill: true, tension: .3 }]));
  if (data.share) mk('c-share', bar(data.share.labels, [
    { label: 'pass', data: data.share.pass, backgroundColor: c.pass, stack: 's' },
    { label: 'fail', data: data.share.fail, backgroundColor: c.fail, stack: 's' },
  ]));
  if (data.volume) mk('c-volume', line(data.volume.labels,
    [{ data: data.volume.values, borderColor: c.purple, backgroundColor: c.purple + '55',
       fill: true, tension: .3 }]));
}

// перерисовка при смене темы
const themeObserver = new MutationObserver(() => {
  const node = document.getElementById('chart-data');
  charts.forEach(ch => ch.destroy());
  charts = [];
  if (node) drawAll(JSON.parse(node.textContent));
});
themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

document.addEventListener('DOMContentLoaded', () => {
  const node = document.getElementById('chart-data');
  if (node && window.Chart) drawAll(JSON.parse(node.textContent));

  // плашка уведомлений
  const bell = document.getElementById('bell'), panel = document.getElementById('alerts-panel');
  if (bell && panel) {
    bell.onclick = e => { e.stopPropagation(); panel.classList.toggle('hidden'); };
    document.addEventListener('click', e => {
      if (!panel.contains(e.target)) panel.classList.add('hidden');
    });
  }

  // тема: сабмит формы на /theme
  const themeBtn = document.getElementById('theme-btn');
  if (themeBtn) {
    const form = document.createElement('form');
    form.method = 'post'; form.action = '/theme'; form.hidden = true;
    const inp = document.createElement('input');
    inp.name = 'value'; inp.value = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    form.appendChild(inp); document.body.appendChild(form);
    themeBtn.onclick = () => form.submit();
  }

  // «Забрать сейчас»
  const fb = document.getElementById('fetch-btn'), toast = document.getElementById('toast');
  if (fb) {
    fb.onclick = async () => {
      const T = window.i18nFetch || { fetching: '...', done: 'OK' };
      fb.disabled = true; fb.textContent = T.fetching;
      try {
        await fetch('/fetch-now', { method: 'POST' });
        toast.textContent = T.done; toast.classList.remove('hidden');
        setTimeout(() => { toast.classList.add('hidden'); location.reload(); }, 1500);
      } catch { fb.disabled = false; }
    };
  }

  // источники: раскрытие строки с кнопкой «в доверенные»
  document.querySelectorAll('.src-main').forEach(tr => {
    tr.onclick = () => {
      const det = tr.nextElementSibling;
      if (det) det.classList.toggle('hidden');
    };
  });
});
