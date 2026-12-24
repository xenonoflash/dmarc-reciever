#!/usr/bin/env python3
"""Самопроверка poller.py на эмуляторе POP3 (agent-poller)."""
import base64
import gzip
import os
import poplib
import socket
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
tmp = tempfile.mkdtemp()
os.environ['DB_PATH'] = os.path.join(tmp, 'test.db')
os.environ['RAW_DIR'] = os.path.join(tmp, 'raw')

from app import config, db, poller
from fake_pop3 import FakePOP3

config.POP3_HOST = 'fake.local'
config.POP3_TLS = 'none'
config.POP3_USER = 'dmarc'
config.POP3_PASS = 'secret'
config.MAIL_DELETE_AFTER_H = 24
db.init_db()

fx = os.path.join(os.path.dirname(__file__), '..', 'fixtures')


def mime(att_name, payload, ctype='application/gzip'):
    b64 = base64.encodebytes(payload).decode('ascii')
    return (f"From: dmarc@sender\r\nTo: rua@didelivery.ru\r\nSubject: Report Domain\r\n"
            f"MIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary=B\r\n\r\n"
            f"--B\r\nContent-Type: text/plain\r\n\r\nreport attached\r\n"
            f"--B\r\nContent-Type: {ctype}; name=\"{att_name}\"\r\n"
            f"Content-Disposition: attachment; filename=\"{att_name}\"\r\n"
            f"Content-Transfer-Encoding: base64\r\n\r\n{b64}--B--\r\n").encode()


msg1 = mime('google.xml.gz', gzip.compress(open(fx + '/yandex.xml', 'rb').read()))   # валидный gz
msg2 = mime('ms.xml', open(fx + '/microsoft.xml', 'rb').read(), 'application/xml')   # валидный plain xml
msg3 = b"From: spam@example.com\r\nSubject: buy now\r\n\r\nThis is not a dmarc report"

FAKE = FakePOP3([msg1, msg2, msg3])


class LocalPOP3(poplib.POP3):
    """Заворачиваем соединение на эмулятор, игнорируя хост."""
    def _create_socket(self, timeout):
        return socket.create_connection(('127.0.0.1', FAKE.port), timeout)


poplib.POP3 = LocalPOP3  # poller использует POP3 при POP3_TLS=none

ok = True


def check(name, cond):
    global ok
    print(('OK  ' if cond else 'FAIL') + ' ' + name)
    ok = ok and cond


# 1. первый сбор: 2 parsed, 1 skipped
st = poller.fetch_once()
check('первый сбор: %s' % st, st['parsed'] == 2 and st['skipped'] == 1 and st['duplicate'] == 0)

# 2. mail_state заполнен
c = db.get_db()
n = c.execute('SELECT count(*) AS n FROM mail_state').fetchone()['n']
check('mail_state: 3 записи', n == 3)

# 3. повторный сбор: дедуп, нули
st = poller.fetch_once()
check('дедуп повторного сбора: %s' % st, st['parsed'] == 0 and st['duplicate'] == 0 and st['skipped'] == 0)

# 4. cleanup_mailbox при MAIL_DELETE_AFTER_H=0: удаляет все 3
config.MAIL_DELETE_AFTER_H = 0
n = poller.cleanup_mailbox()
check('cleanup_mailbox удалил %d писем' % n, n == 3)
check('сервер зафиксировал DELE: %s' % FAKE.deleted, sorted(FAKE.deleted) == [1, 2, 3])
c = db.get_db()
n = c.execute('SELECT count(*) AS n FROM mail_state WHERE deleted_at IS NOT NULL').fetchone()['n']
check('mail_state: deleted_at проставлен (3)', n == 3)

# 5. ящик опустел, сбор не падает
FAKE.messages = [m for i, m in enumerate(FAKE.messages, 1) if i not in FAKE.deleted]
FAKE.deleted = []
st = poller.fetch_once()
check('сбор из пустого ящика: %s' % st, st['parsed'] == 0 and st['skipped'] == 0)

# 6. отчёты реально в БД
c = db.get_db()
n = c.execute('SELECT count(*) AS n FROM reports').fetchone()['n']
n2 = c.execute('SELECT count(*) AS n FROM report_records').fetchone()['n']
check('в БД %d отчётов / %d записей' % (n, n2), n == 2 and n2 == 2)
raws = os.listdir(os.environ['RAW_DIR'])
check('мусорное письмо сохранено в raw: %s' % raws, any(x.endswith('.eml.gz') for x in raws))

FAKE.stop()
print('\nИТОГ: ' + ('ВСЕ ТЕСТЫ ПРОЙДЕНЫ' if ok else 'ЕСТЬ ОШИБКИ'))
sys.exit(0 if ok else 1)
