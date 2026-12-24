"""Конфигурация из переменных окружения (см. .env.example)."""
import os
import threading
from pathlib import Path

# --- база и файлы ---
DB_PATH = os.environ.get('DB_PATH', '/data/dmarc.db')
RAW_DIR = Path(os.environ.get('RAW_DIR', '/data/raw'))

# --- веб ---
LISTEN_HOST = os.environ.get('LISTEN_HOST', '0.0.0.0')
LISTEN_PORT = int(os.environ.get('LISTEN_PORT', '8080') or 8080)
# ALLOWED_IPS: CIDR через запятую; пусто = доступ всем (по умолчанию, порт закрывается фаерволом)
ALLOWED_IPS = [n.strip() for n in os.environ.get('ALLOWED_IPS', '').replace(';', ',').split(',') if n.strip()]

# язык интерфейса по умолчанию: ru | en (переключение флажком в шапке сохраняется в cookie)
DEFAULT_LANG = os.environ.get('DEFAULT_LANG', 'ru').strip().lower() or 'ru'

# наш домен (концепция: один контейнер = один домен)
OUR_DOMAIN = os.environ.get('OUR_DOMAIN', '').strip().lower()

# лимит raw-кеша (data/raw), МБ — старые файлы вытесняются первыми
RAW_CACHE_LIMIT_MB = int(os.environ.get('RAW_CACHE_LIMIT_MB', '30') or 30)

# --- POP3 ---
POP3_HOST = os.environ.get('POP3_HOST', '').strip()
POP3_TLS = os.environ.get('POP3_TLS', 'ssl').strip().lower()  # ssl | starttls | none
POP3_PORT = int(os.environ.get('POP3_PORT') or (995 if POP3_TLS == 'ssl' else 110))
POP3_USER = os.environ.get('POP3_USER', '').strip()
POP3_PASS = os.environ.get('POP3_PASS', '')

# --- поведение ---
POLL_INTERVAL_MIN = int(os.environ.get('POLL_INTERVAL_MIN', '60') or 60)
MAIL_DELETE_AFTER_H = int(os.environ.get('MAIL_DELETE_AFTER_H', '24') or 24)
RDNS_ENABLED = os.environ.get('RDNS_ENABLED', '1') == '1'
GEOIP_DB = os.environ.get('GEOIP_DB', '/app/geoip/GeoLite2-Country.mmdb').strip()

# Событие для немедленного прогона сбора (кнопка «Забрать сейчас»)
FETCH_EVENT = threading.Event()
