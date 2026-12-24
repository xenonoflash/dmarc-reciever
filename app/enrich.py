"""Обогащение IP источников: RDNS + GeoIP + whois-организации. Фоновый поток."""
import datetime
import socket
import threading
import time

from . import db

_stop = threading.Event()

# TTL ip_info: гео/rdns перезапрашиваются, если запись старше N дней
STALE_DAYS = 7
# сколько whois-запросов за один цикл фонового потока
WHOIS_PER_CYCLE = 3


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _now_minus(days):
    return (datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(days=days)).strftime('%Y-%m-%dT%H:%M:%SZ')


def _geo_reader():
    """Reader GeoLite2-Country; None если база не задана/не открылась."""
    from . import settings
    path = settings.get_setting('geoip_db')
    if not path:
        return None
    try:
        import maxminddb
        if hasattr(maxminddb, 'open'):
            return maxminddb.open(path)          # API 1.x-2.x
        return maxminddb.open_database(path)     # API 3.x
    except Exception:
        return None


def enrich_batch(batch=25) -> int:
    """Один цикл: новые и протухшие ip_info (TTL STALE_DAYS) + хвост whois-очереди."""
    conn = db.get_db()
    cutoff = _now_minus(STALE_DAYS)
    rows = conn.execute(
        'SELECT DISTINCT rr.source_ip AS ip FROM report_records rr '
        'LEFT JOIN ip_info i ON i.ip = rr.source_ip '
        "WHERE rr.source_ip IS NOT NULL AND (i.ip IS NULL OR i.updated <= ?) LIMIT ?",
        (cutoff, batch)).fetchall()
    reader = _geo_reader()
    n = 0
    for row in rows:
        ip = row['ip']
        rdns = None
        try:
            rdns = socket.gethostbyaddr(ip)[0]
        except Exception:
            rdns = None
        country = None
        # приоритет: страна из регионального whois (точнее реестра), затем GeoLite2
        w = conn.execute('SELECT country FROM whois_cache WHERE ip=?', (ip,)).fetchone()
        if w and w['country']:
            country = w['country']
        if not country and reader:
            try:
                country = ((reader.get(ip) or {}).get('country') or {}).get('iso_code')
            except Exception:
                country = None
        conn.execute(
            'INSERT INTO ip_info(ip, rdns, country, updated) VALUES(?,?,?,?) '
            'ON CONFLICT(ip) DO UPDATE SET rdns=excluded.rdns, country=excluded.country, updated=excluded.updated',
            (ip, rdns, country, _now()))
        n += 1
    conn.commit()
    if reader:
        reader.close()

    # whois: по чуть-чуть, чтобы не долбить серверы
    from . import whois
    wrows = conn.execute(
        'SELECT DISTINCT rr.source_ip AS ip FROM report_records rr '
        'LEFT JOIN whois_cache w ON w.ip = rr.source_ip '
        "WHERE rr.source_ip IS NOT NULL AND (w.ip IS NULL OR w.updated <= ?) LIMIT ?",
        (whois.stale_cutoff(), WHOIS_PER_CYCLE)).fetchall()
    done, failed = 0, 0
    for row in wrows:
        try:
            whois.resolve_ip(row['ip'])
            done += 1
        except Exception as e:
            failed += 1
            print(time.strftime('%Y-%m-%d %H:%M:%S'), '[enrich] whois:', repr(e), flush=True)
        time.sleep(whois.POLITE_SLEEP)
    if wrows:
        from . import jobs
        jobs.log('whois', 'обработано %d: ok=%d fail=%d (очередь: %d)' % (
            len(wrows), done, failed, len(wrows) - done), 'warn' if failed else 'ok')
    return n


def _loop():
    socket.setdefaulttimeout(5)
    while not _stop.is_set():
        try:
            enrich_batch()
        except Exception as e:
            print(time.strftime('%Y-%m-%d %H:%M:%S'), '[enrich] ошибка:', repr(e), flush=True)
            try:
                from . import jobs
                jobs.log('enrich', repr(e)[:300], 'error')
            except Exception:
                pass
        _stop.wait(60)


def start():
    t = threading.Thread(target=_loop, name='enrich', daemon=True)
    t.start()
    return t
