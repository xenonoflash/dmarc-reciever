"""История фоновых заданий: единая точка записи jobs_log."""
import datetime
import time

from . import db

_LAST = {}  # job -> (last_message, ts) для дедупа спама


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def log(job, detail='', status='ok'):
    """Запись в jobs_log. Спам-сообщения подряд дедупятся (не пишем одинаковое чаще 1/ч)."""
    if not job:
        return
    conn = db.get_db()
    prev = _LAST.get(job)
    if prev and prev[0] == detail and status == 'ok' \
            and (time.time() - prev[1]) < 3600:
        return
    _LAST[job] = (detail, time.time())
    conn.execute('INSERT INTO jobs_log(ts, job, detail, status) VALUES(?,?,?,?)',
                 (_now(), job, detail or '', status))
    # держим историю компактной: последние 1000 строк
    conn.execute('DELETE FROM jobs_log WHERE id NOT IN '
                 '(SELECT id FROM jobs_log ORDER BY id DESC LIMIT 1000)')
    conn.commit()


def recent(limit=100):
    return [dict(r) for r in db.get_db().execute(
        'SELECT * FROM jobs_log ORDER BY id DESC LIMIT ?', (limit,))]
