"""Настройки из БД с фолбэком на переменные окружения (env — bootstrap-значения)."""
from . import config

_KEYS = ('pop3_host', 'pop3_port', 'pop3_tls', 'pop3_user', 'pop3_pass',
         'poll_interval_min', 'mail_delete_after_h', 'rdns_enabled', 'geoip_db',
         'our_domain')


def _env_default(key):
    return {
        'pop3_host': config.POP3_HOST, 'pop3_port': str(config.POP3_PORT),
        'pop3_tls': config.POP3_TLS, 'pop3_user': config.POP3_USER,
        'pop3_pass': config.POP3_PASS,
        'poll_interval_min': str(config.POLL_INTERVAL_MIN),
        'mail_delete_after_h': str(config.MAIL_DELETE_AFTER_H),
        'rdns_enabled': '1' if config.RDNS_ENABLED else '0',
        'geoip_db': config.GEOIP_DB, 'our_domain': '',
    }[key]


def get_setting(key: str) -> str:
    from . import db
    if key not in _KEYS:
        raise KeyError(key)
    row = db.get_db().execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
    return row['value'] if row else _env_default(key)


def set_settings(values: dict):
    from . import db
    conn = db.get_db()
    for k, v in values.items():
        if k in _KEYS:
            conn.execute('INSERT INTO settings(key, value) VALUES(?,?) '
                         'ON CONFLICT(key) DO UPDATE SET value=excluded.value', (k, str(v)))
    conn.commit()


def pop3_settings() -> dict:
    return {
        'host': get_setting('pop3_host'),
        'port': int(get_setting('pop3_port') or 995),
        'tls': get_setting('pop3_tls') or 'ssl',
        'user': get_setting('pop3_user'),
        'pass': get_setting('pop3_pass'),
    }


def poll_interval_min() -> int:
    return int(get_setting('poll_interval_min') or 60)


def mail_delete_after_h() -> int:
    return int(get_setting('mail_delete_after_h') or 24)
