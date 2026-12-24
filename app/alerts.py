"""Алерты (всплеск fail, новый незнакомый IP, политика p=none) + «Плашка» в шапке."""
import datetime

from . import db

# Порог всплеска: >20% писем за сутки fail (не считая доверенных) и >= 100 писем
SPIKE_RATIO = 0.20
SPIKE_MIN = 100

_T = {
    'newip_ru': 'Новый источник в отчётах DMARC',
    'newip_en': 'New source in DMARC reports',
    'newip_body_ru': 'IP {ip} ({rdns}{country}) впервые появился в отчётах: {n} писем от {hfrom}. Не в списке доверенных.',
    'newip_body_en': 'IP {ip} ({rdns}{country}) appeared for the first time: {n} messages from {hfrom}. Not trusted yet.',
    'spike_ru': 'Всплеск неудач DMARC за последние сутки',
    'spike_en': 'DMARC failure spike in the last 24h',
    'spike_body_ru': '{fail} из {total} писем ({pct}%) провалили DMARC. Возможен спуфинг от имени домена.',
    'spike_body_en': '{fail} of {total} messages ({pct}%) failed DMARC. Possible spoofing of the domain.',
    'policy_ru': 'Политика домена всё ещё p=none',
    'policy_en': 'Domain policy is still p=none',
    'policy_body_ru': 'DMARC-запись домена {domain} в режиме p=none — нарушения не блокируются. После стабилизации отчётов поднимите до p=quarantine.',
    'policy_body_en': 'DMARC policy for {domain} is p=none — violations are not blocked. Consider moving to p=quarantine once reports are stable.',
}


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _add(conn, key, typ, sev, t_ru, b_ru, t_en, b_en):
    cur = conn.execute(
        'INSERT OR IGNORE INTO alerts(key, type, severity, title_ru, title_en, text_ru, text_en, created_at, is_read)'
        ' VALUES(?,?,?,?,?,?,?,?,0)',
        (key, typ, sev, t_ru, b_ru, t_en, b_en, _now()))
    return cur.rowcount == 1


def evaluate() -> int:
    """Пересчёт правил, вызывается после каждого сбора. Возвращает число новых алертов."""
    conn = db.get_db()
    created = 0
    cutoff = (datetime.datetime.now(datetime.timezone.utc)
              - datetime.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ')

    from . import trusted as tmod
    tr_ips, _tr_dom, tr_nets, tr_rdns = tmod.trusted_data(conn)
    # RDNS-домены доверенных групп: ip -> rdns (для гашения алертов по всей группе)
    rdns_by_ip = {r['ip']: (r['rdns'] or '') for r in conn.execute(
        'SELECT ip, rdns FROM ip_info WHERE rdns IS NOT NULL')}

    # --- 1. новые незнакомые IP за последние сутки ---
    rows = conn.execute(
        "SELECT rr.source_ip AS ip, SUM(rr.count) AS n, MAX(rr.header_from) AS hfrom "
        "FROM report_records rr JOIN reports r ON r.id = rr.report_id "
        "WHERE r.date_end >= ? AND rr.source_ip NOT IN (SELECT value FROM trusted WHERE kind='ip') "
        "GROUP BY rr.source_ip", (cutoff,)).fetchall()
    seen = {r['key'] for r in conn.execute("SELECT key FROM alerts WHERE type='newip'")}
    for r in rows:
        if r['ip'] in seen or tmod.is_trusted_ip(r['ip'], tr_ips, tr_nets):
            continue
        info = conn.execute('SELECT rdns, country FROM ip_info WHERE ip=?', (r['ip'],)).fetchone()
        rdns = info['rdns'] if info and info['rdns'] else '-'
        country = ', ' + info['country'] if info and info['country'] else ''
        created += _add(conn, 'newip:%s' % r['ip'], 'newip', 'warning',
                        _T['newip_ru'],
                        _T['newip_body_ru'].format(ip=r['ip'], rdns=rdns, country=country,
                                                   n=r['n'], hfrom=r['hfrom'] or '?'),
                        _T['newip_en'],
                        _T['newip_body_en'].format(ip=r['ip'], rdns=rdns, country=country,
                                                   n=r['n'], hfrom=r['hfrom'] or '?'))

    # --- 2. всплеск fail за сутки ---
    tot = conn.execute(
        "SELECT COALESCE(SUM(rr.count),0) AS total, "
        "COALESCE(SUM(CASE WHEN rr.evaluated=0 THEN rr.count ELSE 0 END),0) AS fails_all, "
        "COALESCE(SUM(CASE WHEN rr.evaluated=0 THEN rr.count ELSE 0 END),0) AS fails "
        "FROM report_records rr JOIN reports r ON r.id = rr.report_id WHERE r.date_end >= ?",
        (cutoff,)).fetchone()
    # исключаем доверенные IP/подсети из числа fail (частично не доверенных)
    _ti = {r['value'] for r in conn.execute("SELECT value FROM trusted WHERE kind='ip'")}
    for r in conn.execute(
            "SELECT rr.source_ip ip, SUM(rr.count) n FROM report_records rr "
            "JOIN reports r ON r.id = rr.report_id WHERE r.date_end >= ? AND rr.evaluated=0 "
            "GROUP BY rr.source_ip", (cutoff,)):
        if tmod.is_trusted_ip(r['ip'], _ti, tr_nets):
            tot['fails'] -= r['n']
    if tot['total'] >= SPIKE_MIN and tot['fails'] / tot['total'] > SPIKE_RATIO:
        pct = round(100 * tot['fails'] / tot['total'])
        created += _add(conn, 'spike:24h', 'spike', 'critical',
                        _T['spike_ru'],
                        _T['spike_body_ru'].format(fail=tot['fails'], total=tot['total'], pct=pct),
                        _T['spike_en'],
                        _T['spike_body_en'].format(fail=tot['fails'], total=tot['total'], pct=pct))

    # --- 3. политика всё ещё p=none ---
    for r in conn.execute("SELECT DISTINCT policy_domain FROM reports WHERE policy_p='none'"):
        created += _add(conn, 'policy:%s' % r['policy_domain'], 'policy', 'info',
                        _T['policy_ru'], _T['policy_body_ru'].format(domain=r['policy_domain']),
                        _T['policy_en'], _T['policy_body_en'].format(domain=r['policy_domain']))
    conn.commit()
    if created:
        try:
            from . import jobs
            jobs.log('alert', 'новых алертов: %d' % created)
        except Exception:
            pass
    return created


def unread_count() -> int:
    return db.get_db().execute('SELECT count(*) AS n FROM alerts WHERE is_read=0').fetchone()['n']
