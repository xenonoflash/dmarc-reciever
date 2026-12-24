"""POP3-сборщик: дедуп по UIDL, парсинг, удаление писем старше MAIL_DELETE_AFTER_H."""
import email
import gzip
import poplib
import re
import ssl
import time
from datetime import datetime, timedelta, timezone

from . import config, db, parser


def _log(msg):
    print(time.strftime('%Y-%m-%d %H:%M:%S'), '[poller]', msg, flush=True)


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _connect(override=None):
    from . import settings
    s = override or settings.pop3_settings()
    if not s['host']:
        raise RuntimeError('POP3_HOST не задан')
    ctx = ssl.create_default_context()
    if s['tls'] == 'ssl':
        M = poplib.POP3_SSL(s['host'], s['port'], context=ctx)
    elif s['tls'] == 'starttls':
        M = poplib.POP3(s['host'], s['port'])
        try:
            M.stls(ctx)
        except poplib.error_proto:
            _log('сервер не поддержал STARTTLS — продолжаем в открытом виде')
    else:
        M = poplib.POP3(s['host'], s['port'])
    M.user(s['user'])
    M.pass_(s['pass'])
    return M


def _server_uidls(M):
    """{uidl: номер_письма} по ответу UIDL."""
    out = {}
    for line in M.uidl()[1]:
        parts = line.decode('ascii', 'replace').split()
        if len(parts) == 2:
            out[parts[1]] = int(parts[0])
    return out


def fetch_once() -> dict:
    """Один проход: новые письма -> парсер -> mail_state. Существующие не трогаем."""
    conn = db.get_db()
    stats = {'parsed': 0, 'duplicate': 0, 'skipped': 0}
    M = _connect()
    try:
        uidls = _server_uidls(M)
        for uidl, num in sorted(uidls.items(), key=lambda x: x[1]):
            if conn.execute('SELECT 1 FROM mail_state WHERE uidl=?', (uidl,)).fetchone():
                continue  # уже обрабатывали: удаление по возрасту делает cleanup_mailbox
            raw = b'\r\n'.join(M.retr(num)[1])
            status = parser.ingest_message(raw)
            msg_id = (email.message_from_bytes(raw).get('Message-ID') or '').strip()
            raw_file = None
            if status == 'skipped':
                # мусорное письмо сохраняем для разбора, чистка кеша его подрежет
                raw_file = 'eml_%s.eml.gz' % re.sub(r'[^A-Za-z0-9._-]', '_', uidl)[-40:]
                with open(parser.config_raw_path(raw_file), 'wb') as fh:
                    fh.write(gzip.compress(raw))
            conn.execute(
                'INSERT OR IGNORE INTO mail_state(uidl, msg_id, raw_file, status, first_seen, deleted_at)'
                ' VALUES(?,?,?,?,?,NULL)',
                (uidl, msg_id, raw_file, status, _now()))
            stats[status] = stats.get(status, 0) + 1
    finally:
        try:
            M.quit()
        except Exception:
            pass
    return stats


def cleanup_mailbox() -> int:
    """DELE для писем старше MAIL_DELETE_AFTER_H (по mail_state). Возвращает число удалённых."""
    from . import settings
    conn = db.get_db()
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=settings.mail_delete_after_h())).strftime('%Y-%m-%dT%H:%M:%SZ')
    rows = conn.execute(
        'SELECT uidl FROM mail_state WHERE deleted_at IS NULL AND first_seen <= ?', (cutoff,)).fetchall()
    if not rows:
        return 0
    M = _connect()
    deleted = []
    try:
        uidls = _server_uidls(M)
        for row in rows:
            num = uidls.get(row['uidl'])
            if num:
                M.dele(num)
                deleted.append(row['uidl'])
        M.quit()
    except Exception:
        try:
            M.rset()
            M.quit()
        except Exception:
            pass
        raise
    conn.executemany('UPDATE mail_state SET deleted_at=? WHERE uidl=?',
                     [(_now(), u) for u in deleted])
    conn.commit()
    return len(deleted)


def test_connection(override=None) -> dict:
    """Проверка подключения со страницы настроек (без обработки писем)."""
    M = _connect(override)
    try:
        n = len(M.uidl()[1])
    finally:
        M.quit()
    return {'ok': True, 'messages': n}


def poll_loop():
    """Фоновый цикл: сбор -> алерты -> чистка ящика -> ожидание интервала/FETCH_EVENT."""
    from . import alerts, jobs, maintenance, settings
    _log('старт poller')
    while True:
        interval = max(1, settings.poll_interval_min()) * 60
        try:
            if settings.pop3_settings()['host']:
                st = fetch_once()
                jobs.log('poll', 'сбор: parsed=%(parsed)d duplicate=%(duplicate)d skipped=%(skipped)d' % st,
                         'warn' if st['skipped'] else 'ok')
                if st['parsed'] or st['duplicate']:
                    _log('сбор: %s' % st)
                    alerts.evaluate()
                n = maintenance.cleanup_raw()
                if n:
                    _log('чистка raw-кеша: -%d файлов' % n)
                    jobs.log('cleanup', 'raw-кеш: удалено %d файлов' % n)
                n = cleanup_mailbox()
                if n:
                    _log('удалено писем старше %s ч: %d' % (settings.mail_delete_after_h(), n))
                    jobs.log('cleanup', 'ящик: удалено %d писем старше %d ч' % (n, settings.mail_delete_after_h()))
            else:
                jobs.log('poll', 'POP3 не настроен', 'warn')
        except Exception as e:
            _log('ошибка цикла: %r' % e)
            try:
                jobs.log('poll', repr(e)[:300], 'error')
            except Exception:
                pass
        config.FETCH_EVENT.wait(timeout=interval)
        config.FETCH_EVENT.clear()
