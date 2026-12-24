#!/usr/bin/env python3
"""E2E-проверка веб-морды на фикстурах: TestClient, без реального ящика (agent-tester)."""
import base64
import gzip
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
tmp = tempfile.mkdtemp()
os.environ['DB_PATH'] = os.path.join(tmp, 'test.db')
os.environ['RAW_DIR'] = os.path.join(tmp, 'raw')
os.environ['GEOIP_DB'] = ''  # без GeoIP

from app import config, db, parser

db.init_db()
fx = os.path.join(os.path.dirname(__file__), '..', 'fixtures')

# наполняем БД: валидный отчёт + крупный fail-всплеск
parser.ingest_payload(open(fx + '/yandex.xml', 'rb').read())
gz = gzip.compress(open(fx + '/microsoft.xml', 'rb').read())
parser.ingest_payload(gz)

from fastapi.testclient import TestClient
from app import web

client = TestClient(web.app)
ok = True


def check(name, cond):
    global ok
    print(('OK  ' if cond else 'FAIL') + ' ' + name)
    ok = ok and cond


# 1-4: страницы отвечают 200
for url, mark in [('/', 'c-daily'), ('/?days=7', 'c-daily'), ('/sources', 'src-tbl'),
                  ('/reports', '<td>Microsoft</td>'), ('/reports/2', 'explain'),
                  ('/settings', 'set-form'), ('/health', 'ok')]:
    r = client.get(url)
    check('%s -> %d' % (url, r.status_code), r.status_code == 200 and mark.encode() in r.content)

# JSON-графики дошли до шаблона
r = client.get('/')
check('chart-data JSON присутствует', b'chart-data' in r.content and b'topips' in r.content)

# язык: флажок
r = client.get('/lang/en', follow_redirects=False)
check('/lang/en -> 303 + cookie', r.status_code == 303 and 'lang=en' in r.headers.get('set-cookie', ''))
r = client.get('/', cookies={'lang': 'en'})
check('EN-интерфейс: Dashboard/Fetch now', b'Dashboard' in r.content and b'Fetch now' in r.content)
r = client.get('/', cookies={'lang': 'ru', 'theme': 'light'})
check('тема light применяется', b'data-theme="light"' in r.content)

# 404
r = client.get('/reports/999')
check('/reports/999 -> 404', r.status_code == 404)

# доверенные: добавить/убрать
r = client.post('/trust', data={'kind': 'ip', 'value': '198.51.100.77', 'action': 'add'},
                follow_redirects=False)
check('/trust add -> 303', r.status_code == 303)
r = client.get('/sources')
check('IP помечен доверенным', b'trusted' in r.content)
r = client.post('/trust', data={'kind': 'ip', 'value': '198.51.100.77', 'action': 'remove'},
                follow_redirects=False)
r = client.get('/sources')
check('доверенность снята', b'>198.51.100.77<' in r.content)

# алерты
from app import alerts
n = alerts.evaluate()
check('alerts.evaluate создал алерты: %d' % n, n >= 1)  # минимум policy:none
r = client.get('/')
check('badge уведомлений в шапке', b'id="bell"' in r.content)
r = client.get('/health')
check('health ok', r.json().get('ok') is True)

# raw download
r = client.get('/reports/2/raw')
check('raw download -> gz', r.status_code == 200 and r.content[:2] == b'\x1f\x8b')

print('\nИТОГ: ' + ('ВСЕ ТЕСТЫ ПРОЙДЕНЫ' if ok else 'ЕСТЬ ОШИБКИ'))
sys.exit(0 if ok else 1)
