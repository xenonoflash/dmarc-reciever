#!/usr/bin/env python3
"""Самопроверка parser.py на фикстурах (agent-parser). Временная БД, /data не трогаем."""
import os
import sys
import tempfile
import gzip
import zipfile
import io

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
tmp = tempfile.mkdtemp()
os.environ['DB_PATH'] = os.path.join(tmp, 'test.db')
os.environ['RAW_DIR'] = os.path.join(tmp, 'raw')

from app import db, parser

db.init_db()
fx = os.path.join(os.path.dirname(__file__), '..', 'fixtures')
ok = True


def check(name, cond):
    global ok
    print(('OK  ' if cond else 'FAIL') + ' ' + name)
    ok = ok and cond


# 1. plain xml
st = parser.ingest_payload(open(fx + '/yandex.xml', 'rb').read())
check('yandex.xml -> parsed', st == 'parsed')
# 2. дубликат по report_id
st = parser.ingest_payload(open(fx + '/yandex.xml', 'rb').read())
check('дубликат -> duplicate', st == 'duplicate')
# 3. без namespace
st = parser.ingest_payload(open(fx + '/microsoft.xml', 'rb').read())
check('microsoft.xml -> parsed', st == 'parsed')
# 4. битый xml
st = parser.ingest_payload(open(fx + '/broken.xml', 'rb').read())
check('broken.xml -> skipped', st == 'skipped')
# 5. не dmarc
st = parser.ingest_payload(open(fx + '/notdmarc.xml', 'rb').read())
check('notdmarc.xml -> skipped', st == 'skipped')
# 6. gz-контейнер
gz = gzip.compress(open(fx + '/yandex.xml', 'rb').read())
st = parser.ingest_payload(gz)
check('gz -> duplicate (yandex уже в БД)', st == 'duplicate')
# 7. zip-контейнер с xml внутри
zb = io.BytesIO()
with zipfile.ZipFile(zb, 'w') as z:
    z.writestr('report.xml', open(fx + '/microsoft.xml', 'rb').read())
st = parser.ingest_payload(zb.getvalue())
check('zip -> duplicate (microsoft уже в БД)', st == 'duplicate')
# 8. письмо с вложением
raw = (b"From: dmarc@yandex.ru\r\nSubject: Report\r\nMIME-Version: 1.0\r\n"
       b"Content-Type: multipart/mixed; boundary=BOUND\r\n\r\n--BOUND\r\n"
       b"Content-Type: application/gzip; name=\"r.gz\"\r\n"
       b"Content-Disposition: attachment; filename=\"r.gz\"\r\n"
       b"Content-Transfer-Encoding: base64\r\n\r\n"
       + __import__('base64').encodebytes(gz) + b"\r\n--BOUND--\r\n")
st = parser.ingest_message(raw)
check('письмо с gz-вложением -> duplicate', st == 'duplicate')

# 9. содержимое БД
c = db.get_db()
reps = c.execute('SELECT * FROM reports').fetchall()
recs = c.execute('SELECT * FROM report_records').fetchall()
check('в БД 2 отчёта', len(reps) == 2)
check('в БД 2 записи', len(recs) == 2)
ya = c.execute("SELECT org_name, policy_p, policy_pct FROM reports WHERE report_id='ya-20261223-0042'").fetchone()
check('yandex поля: %s / %s / %s' % (ya['org_name'], ya['policy_p'], ya['policy_pct']),
      ya['org_name'] == 'mail.yandex.ru' and ya['policy_p'] == 'none' and ya['policy_pct'] == 100)
ms = c.execute("SELECT SUM(count) AS cnt, source_ip, evaluated FROM report_records WHERE source_ip='198.51.100.77'").fetchone()
check('microsoft запись: SUM(count)=1240, evaluated=0', ms['cnt'] == 1240 and ms['evaluated'] == 0)
check('raw-файлы сохранены (%s)' % len(list(os.listdir(os.environ['RAW_DIR']))),
      len(list(os.listdir(os.environ['RAW_DIR']))) == 2)

print('\nИТОГ: ' + ('ВСЕ ТЕСТЫ ПРОЙДЕНЫ' if ok else 'ЕСТЬ ОШИБКИ'))
sys.exit(0 if ok else 1)
