#!/usr/bin/env python3
"""E2E v3: карточка IP, группировка по подсетям, доверенность CIDR, алерты (agent-tester).
Whois-lookup мокается — детерминированно; живая сеть проверяется в test_whois.py."""
import gzip
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
tmp = tempfile.mkdtemp()
os.environ['DB_PATH'] = os.path.join(tmp, 'test.db')
os.environ['RAW_DIR'] = os.path.join(tmp, 'raw')
os.environ['GEOIP_DB'] = ''

from app import db, parser, whois

db.init_db()
parser.ingest_payload(gzip.compress(open(os.path.join(
    os.path.dirname(__file__), '..', 'fixtures', 'microsoft.xml'), 'rb').read()))  # 198.51.100.77

# второй IP той же подсети + одиночный без whois
db.get_db().execute(
    "INSERT INTO report_records(report_id, source_ip, count, dkim_pass, spf_pass, evaluated, header_from)"
    " SELECT id, '198.51.100.78', 10, 0,0,0,'didelivery.ru' FROM reports")
db.get_db().execute(
    "INSERT INTO report_records(report_id, source_ip, count, dkim_pass, spf_pass, evaluated, header_from)"
    " SELECT id, '203.0.113.9', 5, 0,0,0,'didelivery.ru' FROM reports")
db.get_db().commit()

# мок: у пары 198.51.100.x общий диапазон, у 203.0.113.9 whois пуст
_MOCK = {'org': 'TestOrg LLC', 'netname': 'TEST-NET', 'country': 'US',
         'abuse': 'abuse@test.org', 'mnt': 'TEST-MNT',
         'net_range': '198.51.100.64 - 198.51.100.95'}
whois.lookup = lambda ip, *_: (
    _MOCK, 'raw', 'whois.test.net') if ip.startswith('198.51.100.') else (
    {'org': None, 'netname': None, 'country': None, 'abuse': None, 'mnt': None,
     'net_range': None}, 'raw', 'whois.test.net')
for ip in ('198.51.100.77', '198.51.100.78', '203.0.113.9'):
    whois.resolve_ip(ip)
# rdns для проверки RDNS-группировки
db.get_db().executemany(
    'INSERT INTO ip_info(ip, rdns, updated) VALUES(?,?,datetime("now"))'
    ' ON CONFLICT(ip) DO UPDATE SET rdns=excluded.rdns',
    [('198.51.100.77', 'host77.trouble-free.net'),
     ('198.51.100.78', 'host78.trouble-free.net'),
     ('203.0.113.9', 'mx9.test.com')])
db.get_db().commit()

from fastapi.testclient import TestClient
from app import web, alerts

client = TestClient(web.app)
ok = True


def check(name, cond):
    global ok
    print(('OK  ' if cond else 'FAIL') + ' ' + name)
    ok = ok and cond


r = client.get('/sources')
check('единый список: IP в data-атрибутах', 'data-ip="198.51.100.77"' in r.text)
check('RDNS-группа в data-net', 'data-net="trouble-free.net"' in r.text)
check('rdns_domain: sec.pri.test.com -> pri.test.com',
      __import__('app.trusted', fromlist=['x']).rdn_domain('sec.pri.test.com') == 'pri.test.com')
check('org в data-org', 'data-org="TestOrg LLC"' in r.text)
check('одиночный 203.0.113.9 присутствует', 'data-ip="203.0.113.9"' in r.text)
check('колонка Организация', 'data-k="org"' in r.text)
check('IP — ссылки на карточку', b'href="/sources/198.51.100.77"' in r.content)
check('галка доверенности в строке', 'trust-btn' in r.text)

# доверенность подсети: обе 198.51.100.x становятся доверенными через один cidr
client.post('/trust', data={'kind': 'cidr', 'value': '198.51.100.64 - 198.51.100.95',
                            'action': 'add', 'note': 'iProjects'}, follow_redirects=False)
row = db.get_db().execute("SELECT cidr, note FROM trusted WHERE kind='cidr'").fetchone()
check('cidr нормализован: %s (note=%s)' % (row['cidr'], row['note']),
      row['cidr'] == '198.51.100.64/27' and row['note'] == 'iProjects')
r = client.get('/sources')
check('значок ★ на обеих строках подсети', r.text.count('>★</span>') >= 2)

# алерты: новые IP из доверенной подсети не алертят
alerts.evaluate()
keys = [a['key'] for a in db.get_db().execute("SELECT key FROM alerts WHERE type='newip'")]
check('нет алертов по доверенной подсети: %s' % keys,
      'newip:198.51.100.77' not in keys and 'newip:198.51.100.78' not in keys)

client.post('/trust', data={'kind': 'cidr', 'value': '198.51.100.64 - 198.51.100.95',
                            'action': 'remove'}, follow_redirects=False)
r = client.get('/sources')
check('после remove подсети значков нет', r.text.count('badge-p pass') == 0)
check('/jobs отвечает', client.get('/jobs').status_code == 200)
jobs_log_page = client.get('/jobs').text
check('jobs-листик в шапке', 'jobs-btn' in jobs_log_page)

# карточка: диапазон, whois-поля, кнопка «вся подсеть»
r = client.get('/sources/198.51.100.77')
check('карточка: net_range', '198.51.100.64 - 198.51.100.95' in r.text)
check('карточка: netname', 'TEST-NET' in r.text)
check('карточка: abuse', 'abuse@test.org' in r.text)
check('карточка: кнопка «вся подсеть»', 'В доверенные (вся подсеть)' in r.text)
check('карточка: raw whois', b'raw' in r.content)
check('некорректный ip -> 404', client.get('/sources/not-an-ip').status_code == 404)

# регресс основных страниц
for u in ['/', '/reports', '/settings', '/health']:
    check(u, client.get(u).status_code == 200)

print('\nИТОГ: ' + ('ВСЕ ТЕСТЫ ПРОЙДЕНЫ' if ok else 'ЕСТЬ ОШИБКИ'))
sys.exit(0 if ok else 1)
