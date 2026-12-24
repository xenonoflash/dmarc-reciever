/* Источники: сортировка, фильтр, группировка по подсетям, тултип доверенности */
'use strict';

document.addEventListener('DOMContentLoaded', () => {
  const body = document.getElementById('src-body');
  const tbl = document.getElementById('src-tbl');
  if (!body || !tbl) return;

  const T = window.SRC_I18N || {};
  const rows = Array.from(body.querySelectorAll('tr'));
  let sortKey = null, sortDir = -1, groupMode = true; // группировка по RDNS включена по умолчанию

  // --- тултип «в доверенные» ---
  let tip = null;
  function closeTip() {
    if (tip) { tip.remove(); tip = null; }
  }
  document.addEventListener('click', e => {
    if (tip && !tip.contains(e.target) && !e.target.classList.contains('trust-btn')) closeTip();
  });

  function openTip(btn, ip) {
    closeTip();
    tip = document.createElement('div');
    tip.className = 'trust-tip';
    tip.innerHTML =
      '<div class="tt-title">' + (T.trust_add || 'Добавить в доверенные') + ' ' + ip + '</div>' +
      '<form class="inline" id="tt-form">' +
      '<input name="note" class="txt" style="max-width:260px" placeholder="' + (T.sources_note || '') + '">' +
      '<button class="mini" type="submit">OK</button></form>';
    document.body.appendChild(tip);
    const r = btn.getBoundingClientRect();
    tip.style.top = (window.scrollY + r.bottom + 6) + 'px';
    tip.style.left = Math.min(window.scrollX + r.left, window.scrollX + window.innerWidth - tip.offsetWidth - 16) + 'px';
    const form = tip.querySelector('#tt-form');
    const note = tip.querySelector('input[name=note]');
    setTimeout(() => note.focus(), 30);
    form.onsubmit = ev => {
      ev.preventDefault();
      const fd = new FormData();
      fd.append('kind', 'ip'); fd.append('value', ip);
      fd.append('action', 'add'); fd.append('note', note.value);
      fetch('/trust', { method: 'POST', body: fd, redirect: 'follow' })
        .then(() => location.reload());
    };
  }

  body.addEventListener('click', e => {
    const trustBtn = e.target.closest('.trust-btn');
    if (trustBtn) {
      e.stopPropagation();
      if (tip && tip.dataset.ip === trustBtn.dataset.ip) { closeTip(); return; }
      openTip(trustBtn, trustBtn.dataset.ip);
      return;
    }
    const untrustBtn = e.target.closest('.untrust-btn');
    if (untrustBtn) {
      e.stopPropagation();
      // подтверждение удаления: маленький тултип с кнопкой
      if (tip && tip.dataset.ip === untrustBtn.dataset.ip) { closeTip(); return; }
      closeTip();
      tip = document.createElement('div');
      tip.className = 'trust-tip';
      tip.dataset.ip = untrustBtn.dataset.ip;
      tip.innerHTML =
        '<div class="tt-title">' + (T.src_untrust_confirm || 'Убрать из доверенных?') + ' ' + untrustBtn.dataset.ip + '</div>' +
        '<button class="mini" id="tt-yes">OK</button>';
      document.body.appendChild(tip);
      const r = untrustBtn.getBoundingClientRect();
      tip.style.top = (window.scrollY + r.bottom + 6) + 'px';
      tip.style.left = Math.min(window.scrollX + r.left, window.scrollX + window.innerWidth - tip.offsetWidth - 16) + 'px';
      tip.querySelector('#tt-yes').onclick = () => {
        const fd = new FormData();
        fd.append('kind', 'ip'); fd.append('value', untrustBtn.dataset.ip);
        fd.append('action', 'remove');
        fetch('/trust', { method: 'POST', body: fd }).then(() => location.reload());
      };
      return;
    }
    const starBtn = e.target.closest('.star-btn');
    if (starBtn) {
      e.stopPropagation();
      const dom = starBtn.dataset.domain;
      const isOn = starBtn.classList.contains('on');
      if (tip && tip.dataset.domain === dom) { closeTip(); return; }
      closeTip();
      tip = document.createElement('div');
      tip.className = 'trust-tip';
      tip.dataset.domain = dom;
      const place = el => {
        const r = el.getBoundingClientRect();
        tip.style.top = (window.scrollY + r.bottom + 6) + 'px';
        tip.style.left = Math.min(window.scrollX + r.left,
          window.scrollX + window.innerWidth - tip.offsetWidth - 16) + 'px';
      };
      if (isOn) {
        // группа уже доверена: подтверждение снятия
        tip.innerHTML =
          '<div class="tt-title">' + (T.src_untrust_confirm || 'Убрать из доверенных?') + ' ' + dom + '</div>' +
          '<button class="mini" id="tt-star-yes">OK</button>';
        document.body.appendChild(tip);
        place(starBtn);
        tip.querySelector('#tt-star-yes').onclick = () => {
          const fd = new FormData();
          fd.append('kind', 'rdns'); fd.append('value', dom); fd.append('action', 'remove');
          fetch('/trust', { method: 'POST', body: fd }).then(() => location.reload());
        };
        return;
      }
      // добавить в доверенные
      tip.innerHTML =
        '<div class="tt-title">' + (T.src_trust_rdns || '') + ' ' + dom + '</div>' +
        '<form class="inline" id="tt-star-form">' +
        '<input name="note" class="txt" style="max-width:260px" value="' + dom + '">' +
        '<button class="mini" type="submit">OK</button></form>';
      document.body.appendChild(tip);
      place(starBtn);
      tip.querySelector('#tt-star-form').onsubmit = ev => {
        ev.preventDefault();
        const fd = new FormData();
        fd.append('kind', 'rdns'); fd.append('value', dom);
        fd.append('action', 'add'); fd.append('note', tip.querySelector('input[name=note]').value);
        fetch('/trust', { method: 'POST', body: fd }).then(() => location.reload());
      };
    }
  });

  // --- рендер: группировка по подсети или плоский список ---
  function render() {
    const flt = (document.getElementById('flt')?.value || '').toLowerCase().trim();
    let list = rows.filter(tr => !flt || tr.textContent.toLowerCase().includes(flt));
    const mk = tr => {
      const d = tr.dataset;
      return { ip: d.ip, net: d.net, org: d.org, country: d.country,
               m: +d.m || 0, rate: +d.rate || 0, last: d.last,
               trusted: +d.trusted, rdns: d.rdns, rdnsTrusted: +d.rdnsTrusted,
               p: +d.p || 0, _tr: tr };
    };
    let data = list.map(mk);

    const cmp = (a, b) => {
      if (!sortKey) return b.m - a.m;
      let x = a[sortKey] === undefined ? '' : a[sortKey];
      let y = b[sortKey] === undefined ? '' : b[sortKey];
      if (typeof x === 'number' || typeof y === 'number')
        return (x - y) * sortDir;
      return String(x).localeCompare(String(y), undefined, { numeric: true }) * sortDir;
    };

    body.innerHTML = '';

    if (groupMode) {
      const groups = {};
      data.forEach(r => {
        const key = r.net || '';
        (groups[key] = groups[key] || []).push(r);
      });
      const garr = Object.entries(groups).map(([net, ips]) => ({
        net, ips, m: ips.reduce((s, r) => s + r.m, 0),
        rate: (() => { const mm = ips.reduce((s, r) => s + r.m, 0),
          pp = ips.reduce((s, r) => s + r.p, 0); return mm ? Math.round(100 * pp / mm) : 0; })(),
        org: ips.find(r => r.org)?.org || '', last: ips.map(r => r.last).sort().pop(),
        trusted: ips.some(r => r.trusted),
        rdnsTrusted: ips.some(r => r.rdnsTrusted),
      })).sort(cmp);
      garr.forEach(g => {
        const hdr = document.createElement('tr');
        hdr.className = 'grp-row' + (g.trusted || g.rdnsTrusted ? ' grp-trusted' : '');
        // статус доверенности группы: вся группа (rdns) или хотя бы один IP
        const wholeTrusted = g.rdnsTrusted;
        // единообразно с плоским списком: статус-звезда в колонке Статус,
        // действие в последней колонке: ☆ добавить группу / ★ снять группу
        const statusIcon = wholeTrusted
          ? '<span class="badge-p pass" title="' + (T.src_rdns_badge || T.sources_trusted || '') + '">★</span>'
          : (g.trusted ? '<span class="badge-p pass" title="' + (T.sources_trusted || '') + '">★</span>' : '');
        const star = g.net
          ? (wholeTrusted
              ? '<button class="mini star-btn on" data-domain="' + g.net + '" title="' + (T.sources_trust_remove || '') + '">✕</button>'
              : '<button class="mini star-btn" data-domain="' + g.net + '" title="' + (T.src_trust_rdns || '') + '">✔</button>')
          : '';
        hdr.innerHTML =
          '<td class="mono" style="cursor:pointer"><span class="tri">▸</span> ' + (g.net || '— без RDNS —') + '</td>' +
          '<td>' + (g.org || '—') + '</td><td colspan="2"></td>' +
          '<td>' + g.m + '</td><td>' + g.rate + '%</td><td class="mono">' + (g.last || '—') + '</td>' +
          '<td class="status-cell">' + statusIcon + '</td>' +
          '<td class="act">' + star + '</td>';
        const toggle = () => {
          const existing = hdr.nextElementSibling;
          const isOpen = existing && existing.classList.contains('grp-ip-row');
          // свернуть: удаляем все строки-члены группы, идущие подряд после заголовка
          if (isOpen) {
            let n = hdr.nextElementSibling;
            while (n && n.classList.contains('grp-ip-row')) {
              const next = n.nextElementSibling;
              n.remove();
              n = next;
            }
            hdr.querySelector('.tri').textContent = '▸';
            return;
          }
          // развернуть: вставляем строки СРАЗУ ПОСЛЕ заголовка
          const frag = document.createDocumentFragment();
          g.ips.slice().sort(cmp).forEach(r => {
            const tr = r._tr.cloneNode(true);
            tr.classList.add('grp-ip-row');
            frag.appendChild(tr);
          });
          hdr.after(frag);
          hdr.querySelector('.tri').textContent = '▾';
        };
        hdr.onclick = e => {
          // клик по звезде/кнопке/ссылке внутри заголовка не переключает группу
          if (e.target.closest('a, button, form')) return;
          toggle();
        };
        body.appendChild(hdr);
      });
    } else {
      data.sort(cmp).forEach(r => body.appendChild(r._tr.cloneNode(true)));
    }
  }

  const grpChk = document.getElementById('grp');
  if (grpChk) grpChk.checked = true;
  render(); // первичная отрисовка: чекбокс отмечен -> список строится группами
  document.getElementById('flt').addEventListener('input', render);
  document.getElementById('grp').addEventListener('change', e => {
    groupMode = e.target.checked; render();
  });
  tbl.querySelectorAll('th.sortable').forEach(th => {
    th.addEventListener('click', () => {
      const k = th.dataset.k;
      if (sortKey === k) sortDir = -sortDir;
      else { sortKey = k; sortDir = (k === 'm' || k === 'rate') ? -1 : 1; }
      tbl.querySelectorAll('th.sortable').forEach(x => x.classList.remove('asc', 'desc'));
      th.classList.add(sortDir === 1 ? 'asc' : 'desc');
      render();
    });
  });
});
