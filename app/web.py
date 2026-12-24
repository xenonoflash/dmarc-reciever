"""Веб-интерфейс: FastAPI + Jinja2 + локальный Chart.js (без CDN)."""
import ipaddress
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import alerts, config, db, i18n, poller
from .settings import get_setting, set_settings

BASE_DIR = Path(__file__).parent
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
templates = Jinja2Templates(directory=str(BASE_DIR / 'templates'))
app.mount('/static', StaticFiles(directory=str(BASE_DIR / 'static')), name='static')

# IP-allowlist (env ALLOWED_IPS): пусто = доступ всем
_ALLOWED_NETS = []
for _n in config.ALLOWED_IPS:
    try:
        _ALLOWED_NETS.append(ipaddress.ip_network(_n, strict=False))
    except ValueError:
        pass


@app.middleware('http')
async def ip_guard(request, call_next):
    if _ALLOWED_NETS:
        client = request.client.host if request.client else ''
        ok = False
        try:
            addr = ipaddress.ip_address(client)
            ok = any(addr in net for net in _ALLOWED_NETS)
        except ValueError:
            pass
        if not ok:
            return PlainTextResponse('403 forbidden', status_code=403)
    return await call_next(request)


def _rd(rows):
    return [dict(r) for r in rows]


def _lang(request):
    l = request.cookies.get('lang', config.DEFAULT_LANG)
    return l if l in ('ru', 'en') else 'ru'


def _render(request, page, template, extra=None):
    lang = _lang(request)
    context = {
        'page': page, 'lang': lang,
        'theme': request.cookies.get('theme', 'dark'),
        'T': i18n.I18N[lang], 'unread': alerts.unread_count(),
        'alerts_list': _rd(db.get_db().execute(
            'SELECT * FROM alerts WHERE is_read=0 ORDER BY id DESC LIMIT 20')),
    }
    context.update(extra or {})
    return templates.TemplateResponse(request, template, context)


def _period(request, default=30):
    try:
        return max(0, int(request.query_params.get('days', default)))
    except ValueError:
        return default


def _where(days):
    """Фильтр периода по дате окончания окна отчёта. 0 = весь период."""
    return "r.date_end >= datetime('now', '-%d days')" % days if days else '1=1'


# --- агрегаты дашборда --------------------------------------------------------

def dashboard_data(days, lang):
    from . import trusted as tmod
    conn = db.get_db()
    W = _where(days)
    j = 'FROM report_records rr JOIN reports r ON r.id = rr.report_id WHERE ' + W

    tot = conn.execute('SELECT SUM(rr.count) m, SUM(rr.evaluated) p ' + j).fetchone()
    kpi = {
        'messages': tot['m'] or 0,
        'passed': tot['p'] or 0,
        'rate': round(100 * (tot['p'] or 0) / tot['m']) if tot['m'] else 0,
        'reports': conn.execute('SELECT count(*) n FROM reports r WHERE ' + W).fetchone()['n'],
    }

    charts = {}
    daily = _rd(conn.execute(
        "SELECT strftime('%Y-%m-%d', r.date_end) d, SUM(rr.count) m, SUM(rr.evaluated) p "
        + j + ' GROUP BY d ORDER BY d'))
    charts['daily'] = {
        'labels': [r['d'] for r in daily],
        'pass': [r['p'] or 0 for r in daily],
        'fail': [(r['m'] or 0) - (r['p'] or 0) for r in daily],
    }
    ft = conn.execute(
        'SELECT SUM(CASE WHEN rr.dkim_pass=0 AND rr.spf_pass=0 THEN rr.count ELSE 0 END) b,'
        ' SUM(CASE WHEN rr.dkim_pass=1 AND rr.spf_pass=0 THEN rr.count ELSE 0 END) do_,'
        ' SUM(CASE WHEN rr.dkim_pass=0 AND rr.spf_pass=1 THEN rr.count ELSE 0 END) so ' + j).fetchone()
    charts['failtypes'] = {
        'labels': [i18n.t(lang, 'fail_dkim_spf'), i18n.t(lang, 'fail_dkim_only'), i18n.t(lang, 'fail_spf_only')],
        'values': [ft['b'] or 0, ft['do_'] or 0, ft['so'] or 0],
    }
    orgs = _rd(conn.execute(
        'SELECT r.org_name o, count(DISTINCT r.id) n FROM reports r WHERE ' + W +
        ' GROUP BY o ORDER BY n DESC LIMIT 8'))
    charts['orgs'] = {'labels': [r['o'] or '?' for r in orgs], 'values': [r['n'] for r in orgs]}
    ips = _rd(conn.execute(
        'SELECT rr.source_ip ip, SUM(rr.count) m ' + j +
        ' GROUP BY ip ORDER BY m DESC LIMIT 10'))
    charts['topips'] = {'labels': [r['ip'] or '?' for r in ips], 'values': [r['m'] for r in ips]}
    hours = {r['h']: r['m'] for r in _rd(conn.execute(
        "SELECT strftime('%H', r.date_end) h, SUM(rr.count) m " + j + ' GROUP BY h'))}
    charts['hourly'] = {'labels': list(range(24)),
                        'values': [hours.get('%02d' % h, 0) for h in range(24)]}
    disp = _rd(conn.execute('SELECT rr.disposition d, SUM(rr.count) m ' + j + ' GROUP BY d'))
    charts['disp'] = {'labels': [r['d'] or 'none' for r in disp], 'values': [r['m'] for r in disp]}
    pols = _rd(conn.execute(
        'SELECT policy_p p, count(DISTINCT policy_domain) n FROM reports r WHERE ' + W +
        ' GROUP BY p'))
    charts['policy'] = {'labels': [r['p'] or '?' for r in pols], 'values': [r['n'] for r in pols]}
    al = conn.execute(
        'SELECT SUM(rr.dkim_pass) dk, SUM(rr.spf_pass) sp,'
        ' SUM(CASE WHEN rr.evaluated=1 THEN rr.count ELSE 0 END) dp,'
        ' SUM(CASE WHEN rr.evaluated=0 THEN rr.count ELSE 0 END) df ' + j).fetchone()
    charts['align'] = {'labels': ['DKIM', 'SPF', 'DMARC ' + i18n.t(lang, 'legend_pass'),
                                  'DMARC ' + i18n.t(lang, 'legend_fail')],
                       'values': [al['dk'] or 0, al['sp'] or 0, al['dp'] or 0, al['df'] or 0]}
    newsrc = _rd(conn.execute(
        "WITH t AS (SELECT rr.source_ip ip, MIN(strftime('%Y-%m-%d', r.date_end)) d "
        'FROM report_records rr JOIN reports r ON r.id = rr.report_id '
        "WHERE rr.source_ip IS NOT NULL GROUP BY ip) "
        "SELECT d, count(*) n FROM t WHERE d >= date('now', '-" + str(max(days, 1)) + " days') GROUP BY d ORDER BY d"))
    charts['newsrc'] = {'labels': [r['d'] for r in newsrc], 'values': [r['n'] for r in newsrc]}
    # по концепции «один домен = один контейнер»: группируем не по policy_domain,
    # а по RDNS-группам источников — видно, какие внешние пулы/провайдеры шлют и как проходят
    share_rows = _rd(conn.execute(
        'SELECT rr.source_ip ip, SUM(rr.evaluated) p, SUM(rr.count) - SUM(rr.evaluated) f ' + j +
        ' GROUP BY rr.source_ip ORDER BY SUM(rr.count) DESC LIMIT 200'))
    share_map = {}
    rdns_map = {r['ip']: (r['rdns'] or '') for r in _rd(conn.execute(
        'SELECT ip, rdns FROM ip_info WHERE rdns IS NOT NULL'))}
    for r in share_rows:
        g = tmod.rdn_domain(rdns_map.get(r['ip'], '')) or '— без RDNS'
        d = share_map.setdefault(g, {'p': 0, 'f': 0})
        d['p'] += r['p'] or 0
        d['f'] += r['f'] or 0
    share = sorted(share_map.items(), key=lambda kv: -(kv[1]['p'] + kv[1]['f']))[:10]
    charts['share'] = {'labels': [k for k, _ in share],
                       'pass': [v['p'] for _, v in share], 'fail': [v['f'] for _, v in share]}
    vol = _rd(conn.execute(
        "SELECT strftime('%Y-%m-%d', r.date_end) d, count(*) n FROM reports r WHERE " + W +
        ' GROUP BY d ORDER BY d'))
    charts['volume'] = {'labels': [r['d'] for r in vol], 'values': [r['n'] for r in vol]}
    return {'kpi': kpi, 'charts': charts,
            'recs': i18n.recommendations(lang),
            'last_reports': _rd(conn.execute(
                'SELECT r.id, r.org_name, r.policy_domain, r.policy_p, r.date_begin, r.date_end,'
                ' COALESCE(SUM(rr.count),0) m, COALESCE(SUM(rr.evaluated),0) p'
                ' FROM reports r LEFT JOIN report_records rr ON rr.report_id = r.id'
                ' WHERE ' + W + ' GROUP BY r.id ORDER BY r.date_end DESC LIMIT 15'))}


# --- страницы -----------------------------------------------------------------

@app.get('/')
def dashboard(request: Request, days: int = 30):
    days = _period(request, 30)
    lang = _lang(request)
    return _render(request, 'dashboard', 'dashboard.html',
                   {'days': days, 'data': dashboard_data(days, lang)})


@app.get('/sources')
def sources(request: Request):
    """Источники: группы по подсетям (из whois net_range) + одиночные IP."""
    days = _period(request, 30)
    conn = db.get_db()
    rows = _rd(conn.execute(
        'SELECT rr.source_ip ip, SUM(rr.count) m, SUM(rr.evaluated) p, MAX(r.date_end) last,'
        ' i.rdns, i.country, i.org_name org, (t.value IS NOT NULL) trusted'
        ' FROM report_records rr JOIN reports r ON r.id = rr.report_id'
        ' LEFT JOIN ip_info i ON i.ip = rr.source_ip'
        " LEFT JOIN trusted t ON t.kind='ip' AND t.value = rr.source_ip"
        ' WHERE ' + _where(days) + ' GROUP BY rr.source_ip ORDER BY m DESC'))
    wrows = {w['ip']: dict(w) for w in conn.execute(
        'SELECT ip, org, netname, abuse, net_range FROM whois_cache')}
    from . import trusted as tmod
    tr_ips, _tr_dom, tr_nets, tr_rdns = tmod.trusted_data(conn)
    for r in rows:
        w = wrows.get(r['ip'])
        r['netname'] = (w or {}).get('netname') or ''
        r['abuse'] = (w or {}).get('abuse') or ''
        r['net_range'] = (w or {}).get('net_range') or ''
        r['org'] = r['org'] or (w or {}).get('org') or ''
        r['trusted'] = bool(r['trusted']) or tmod.is_trusted_ip(r['ip'], tr_ips, tr_nets)
        r['rdns_group'] = tmod.rdn_domain(r['rdns']) if r['rdns'] else ''
        # вся RDNS-группа доверена = её домен в trusted(kind='rdns')
        r['rdns_trusted'] = bool(r['rdns_group']) and r['rdns_group'].lower() in tr_rdns
    return _render(request, 'sources', 'sources.html', {'days': days, 'rows': rows})


@app.get('/reports')
def reports(request: Request):
    days = _period(request, 30)
    rows = _rd(db.get_db().execute(
        'SELECT r.*, COALESCE(SUM(rr.count),0) m, COALESCE(SUM(rr.evaluated),0) p'
        ' FROM reports r LEFT JOIN report_records rr ON rr.report_id = r.id'
        ' WHERE ' + _where(days) + ' GROUP BY r.id ORDER BY r.date_end DESC LIMIT 200'))
    return _render(request, 'reports', 'reports.html', {'days': days, 'rows': rows})


@app.get('/reports/{rid}')
def report_detail(request: Request, rid: int):
    lang = _lang(request)
    conn = db.get_db()
    r = conn.execute('SELECT * FROM reports WHERE id=?', (rid,)).fetchone()
    if not r:
        return PlainTextResponse('404', status_code=404)
    r = dict(r)
    trusted_ips = {x['value'] for x in conn.execute("SELECT value FROM trusted WHERE kind='ip'")}
    trusted_dom = {x['value'].lower() for x in conn.execute("SELECT value FROM trusted WHERE kind='domain'")}
    recs = []
    for rec in _rd(conn.execute('SELECT * FROM report_records WHERE report_id=? ORDER BY count DESC', (rid,))):
        phrase, cls = i18n.explain_record(lang, rec, trusted_ips, trusted_dom)
        rec['explain'], rec['cls'] = phrase, cls
        recs.append(rec)
    r['policy_explain'] = i18n.explain_policy(lang, r['policy_p'], r['policy_pct'])
    return _render(request, 'reports', 'report.html', {'r': r, 'recs': recs})


@app.get('/reports/{rid}/raw')
def report_raw(rid: int):
    row = db.get_db().execute('SELECT raw_file FROM reports WHERE id=?', (rid,)).fetchone()
    if not row or not row['raw_file']:
        return PlainTextResponse('404', status_code=404)
    path = config.RAW_DIR / row['raw_file']
    if not path.exists():
        return PlainTextResponse('404 (raw-кеш вытеснен)', status_code=404)
    return FileResponse(path, media_type='application/gzip', filename=row['raw_file'])


@app.get('/sources/{ip}')
def source_card(request: Request, ip: str):
    """Карточка источника: полный whois + кнопка «Обновить» (перезапрос, TTL игнор)."""
    from . import whois as w
    from . import trusted as tmod
    conn = db.get_db()
    # отдаём только корректные IP, реально встречавшиеся в отчётах
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        return PlainTextResponse('404', status_code=404)
    tr_ips, _tr_dom, tr_nets, tr_rdns = tmod.trusted_data(conn)
    card_rdns = (conn.execute('SELECT rdns FROM ip_info WHERE ip=?', (ip,)).fetchone() or {'rdns': None})
    card_rdns_dom = tmod.rdn_domain(card_rdns['rdns']) if card_rdns['rdns'] else ''
    card_rdns_trusted = bool(card_rdns_dom) and card_rdns_dom.lower() in tr_rdns
    rec = conn.execute(
        'SELECT SUM(rr.count) m, SUM(rr.evaluated) p, MIN(r.date_begin) first, MAX(r.date_end) last,'
        ' GROUP_CONCAT(DISTINCT rr.header_from) hfrom'
        ' FROM report_records rr JOIN reports r ON r.id = rr.report_id WHERE rr.source_ip = ?',
        (ip,)).fetchone()
    if not rec or not rec['m']:
        return PlainTextResponse('404', status_code=404)
    wrow = w.resolve_ip(ip)
    info = conn.execute('SELECT * FROM ip_info WHERE ip=?', (ip,)).fetchone()
    is_trusted = bool(conn.execute("SELECT 1 FROM trusted WHERE kind='ip' AND value=?", (ip,)).fetchone())
    rec = dict(rec)
    return _render(request, 'sources', 'source.html', {
        'ip': ip, 'rec': rec, 'info': dict(info) if info else None,
        'w': dict(wrow) if wrow else None, 'is_trusted': is_trusted,
        'net_trusted': tmod.is_trusted_ip(ip, tr_ips, tr_nets) if not is_trusted else False,
        'rdns_trusted': card_rdns_trusted if not (is_trusted or tmod.is_trusted_ip(ip, tr_ips, tr_nets)) else False,
        'rdns_domain': card_rdns_dom,
        'rdns': card_rdns['rdns'] or '',
        'hfrom': [h for h in (rec['hfrom'] or '').split(',') if h][:5],
    })


@app.post('/sources/{ip}/whois-refresh')
def source_whois_refresh(request: Request, ip: str):
    """Кнопка «Обновить»: перезапрос whois и запись в whois_cache/ip_info."""
    from . import whois as w
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        return PlainTextResponse('404', status_code=404)
    w.resolve_ip(ip, force=True)
    return RedirectResponse('/sources/' + ip, status_code=303)


@app.get('/settings')
def settings_page(request: Request):
    lang = _lang(request)
    vals = {k: get_setting(k) for k in ('poll_interval_min', 'mail_delete_after_h', 'rdns_enabled')}
    return _render(request, 'settings', 'settings.html',
                   {'vals': vals, 'saved': request.query_params.get('saved') == '1'})


@app.post('/settings')
def settings_save(request: Request,
                  poll_interval_min: str = Form('60'), mail_delete_after_h: str = Form('24'),
                  rdns_enabled: str = Form('0')):
    """В веб-морде правим только поведение. POP3, наш домен и GeoIP — только env."""
    set_settings({'poll_interval_min': poll_interval_min,
                  'mail_delete_after_h': mail_delete_after_h,
                  'rdns_enabled': rdns_enabled})
    return RedirectResponse('/settings?saved=1', status_code=303)


@app.post('/settings/test')
def settings_test():
    """Проверка POP3 с параметрами из env (form больше не источник)."""
    from .settings import pop3_settings
    try:
        res = poller.test_connection(pop3_settings())
        return {'ok': True, 'messages': res['messages']}
    except Exception as e:
        return {'ok': False, 'error': repr(e)}


@app.post('/fetch-now')
def fetch_now():
    config.FETCH_EVENT.set()
    return {'ok': True}


@app.post('/trust')
def trust(request: Request, kind: str = Form('ip'), value: str = Form(''),
          action: str = Form('add'), note: str = Form('')):
    """Доверенность: ip / cidr / domain. cidr принимает диапазон whois или CIDR."""
    from . import trusted as tmod
    conn = db.get_db()
    value = value.strip()
    if action == 'add' and value:
        cidr = None
        if kind == 'cidr':
            norm = tmod.normalize_cidr(value)
            if not norm:
                return RedirectResponse('/sources', status_code=303)
            value, cidr = norm
        conn.execute(
            'INSERT INTO trusted(kind, value, cidr, note, added_at) VALUES(?,?,?,?,datetime("now"))'
            ' ON CONFLICT(value) DO UPDATE SET note=excluded.note',
            (kind, value, cidr, note.strip() or None))
    elif action == 'remove':
        conn.execute('DELETE FROM trusted WHERE kind=? AND value=?', (kind, value))
    conn.commit()
    return RedirectResponse(request.headers.get('referer') or '/sources', status_code=303)


@app.post('/alerts/{aid}/read')
def alert_read(request: Request, aid: int):
    conn = db.get_db()
    conn.execute('UPDATE alerts SET is_read=1 WHERE id=?', (aid,))
    conn.commit()
    return RedirectResponse(request.headers.get('referer') or '/', status_code=303)


@app.post('/alerts/read-all')
def alert_read_all(request: Request):
    conn = db.get_db()
    conn.execute('UPDATE alerts SET is_read=1')
    conn.commit()
    return RedirectResponse(request.headers.get('referer') or '/', status_code=303)


@app.get('/lang/{l}')
def set_lang(request: Request, l: str):
    if l not in ('ru', 'en'):
        l = 'ru'
    resp = RedirectResponse(request.headers.get('referer') or '/', status_code=303)
    resp.set_cookie('lang', l, max_age=365 * 24 * 3600)
    return resp


@app.post('/theme')
def set_theme(request: Request, value: str = Form('dark')):
    resp = RedirectResponse(request.headers.get('referer') or '/', status_code=303)
    resp.set_cookie('theme', 'light' if value == 'light' else 'dark', max_age=365 * 24 * 3600)
    return resp


@app.get('/jobs')
def jobs_page(request: Request):
    from . import jobs as j
    return _render(request, 'jobs', 'jobs.html', {'log': j.recent(200)})


@app.get('/health')
def health():
    try:
        db.get_db().execute('SELECT 1')
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': repr(e)}
