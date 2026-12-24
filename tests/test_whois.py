#!/usr/bin/env python3
"""Проверка whois-модуля: живой RIPE (порт 43 из песочницы ходит) + парсер полей."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
tmp = tempfile.mkdtemp()
os.environ['DB_PATH'] = os.path.join(tmp, 'test.db')
os.environ['RAW_DIR'] = os.path.join(tmp, 'raw')

from app import db, whois

db.init_db()
ok = True


def check(name, cond):
    global ok
    print(('OK  ' if cond else 'FAIL') + ' ' + name)
    ok = ok and cond


# 1. живой запрос к RIPE: Yandex-сеть
fields, raw, server = whois.lookup('87.250.233.11')
check('RIPE ответил (сервер: %s)' % server, bool(raw))
check('org распарсен: %r' % fields['org'], fields['org'] and 'YANDEX' in fields['org'].upper())
check('country=RU', fields['country'] == 'RU')
check('netname: %r' % fields['netname'], bool(fields['netname']))

# 2. resolve_ip кладёт в кеш и синкает ip_info
row = whois.resolve_ip('87.250.233.11')
check('whois_cache запись создана', row is not None and row['org'])
c = db.get_db()
info = c.execute('SELECT org_name FROM ip_info WHERE ip=?', ('87.250.233.11',)).fetchone()
check('ip_info.org_name синхронизирован: %r' % (info and info['org_name']),
      info is not None and bool(info['org_name']))

# 3. TTL: свежая запись не перезапрашивается (эмулируем: меняем updated на старую)
old = '2020-01-01T00:00:00Z'
c.execute('UPDATE whois_cache SET updated=? WHERE ip=?', (old, '87.250.233.11'))
c.commit()
row = whois.resolve_ip('87.250.233.11')
check('протухшая запись перезапрошена (updated > 2020)', row['updated'] != old)

# 4. force-перезапрос
row = whois.resolve_ip('87.250.233.11', force=True)
check('force=True отработал', row is not None and row['updated'])

# 5. ARIN-формат парсится (фикстура без сети)
arin = '''OrgName:        Google LLC
NetName:        GOOGLE
Country:        US
OrgAbuseEmail:  abuse@google.com
ReferralServer: rwhois://rwhois.arin.net:4321
'''
f = whois.parse_fields(arin)
check('ARIN: org=%s' % f['org'], f['org'] == 'Google LLC')
check('ARIN: country=US, abuse', f['country'] == 'US' and f['abuse'] == 'abuse@google.com')
ref = whois._referral(arin)
check('реферал: %s' % (ref,), ref == ('rwhois.arin.net', 4321))

print('\nИТОГ: ' + ('ВСЕ ТЕСТЫ ПРОЙДЕНЫ' if ok else 'ЕСТЬ ОШИБКИ'))
sys.exit(0 if ok else 1)
