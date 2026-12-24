"""Whois по IP: порт 43, маппинг IANA-делегирований -> RIR, refer-цепочка как fallback.
Расширенные поля (netname, диапазон, abuse, mnt-by), кеш в БД.

Править здесь:
- WHOIS_TTL_DAYS — срок жизни записи (дней), кнопка «Обновить» игнорирует TTL.
"""
import datetime
import ipaddress
import re
import socket
import time

from . import db

# --- настройка ---
WHOIS_TTL_DAYS = 30      # срок жизни записи whois в кеше (месяц)
QUERY_TIMEOUT = 10
MAX_HOPS = 3
POLITE_SLEEP = 1.0
IANA_SERVER = 'whois.iana.org'
IANA_PORT = 43
IANA_CSV_URL = 'https://www.iana.org/assignments/ipv4-address-space/ipv4-address-space.csv'

# ключи org-поля в порядке приоритета: org-name -> OrgName -> organization ->
# owner -> mnt-by -> сырой org-id (ORG-XXX) в самом конце. descr сознательно
# не используем: там мусор вида "This space is statically assigned."
_ORG_PATTERNS = (
    r'^org-name:\s*(.+?)\s*$',          # RIPE, объект организации
    r'^OrgName:\s*(.+?)\s*$',           # ARIN
    r'^organization:\s*(.+?)\s*$',      # APNIC/LACNIC
    r'^owner:\s*(.+?)\s*$',             # LACNIC
    r'^mnt-by:\s*(.+?)\s*$',            # fallback: держатель объекта (IPROJECTS-MNT)
    r'^org:\s*(.+?)\s*$',               # в самом конце: сырой id ORG-XXX
)
_NETNAME_RE = r'^(?:netname|NetName):\s*(.+?)\s*$'
_COUNTRY_RE = r'^(?:country|Country):\s*([A-Za-z]{2})\s*$'
_ABUSE_RE = r"% Abuse contact for '(.+?)'\s+is\s+'?([\w.+-]+@[\w.-]+)'?"
_MNT_RE = r'^mnt-by:\s*(\S+)\s*$'
_INETNUM_RE = r'^(?:inetnum|inet6num|NetRange):\s*(.+?)\s*$'
_REFER_RE = r'^(?:refer|ReferralServer):\s*(\S+)\s*$'
_ORGID_RE = r'^ORG-[A-Za-z0-9-]+$'


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def stale_cutoff():
    return (datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(days=WHOIS_TTL_DAYS)).strftime('%Y-%m-%dT%H:%M:%SZ')


# --- маппинг IANA -> RIR (файл делегирований, кеш в памяти на сутки) ----------

_iana_cache = None
_iana_ts = 0.0
_IANA_TTL = 86400


def iana_map():
    """[(сеть, whois-сервер)] из CSV IANA; None если файла нет и не скачался."""
    global _iana_cache, _iana_ts
    if _iana_cache is not None and time.time() - _iana_ts < _IANA_TTL:
        return _iana_cache
    try:
        import csv
        import io
        import urllib.request
        req = urllib.request.Request(IANA_CSV_URL, headers={'User-Agent': 'dmarc-receiver'})
        data = urllib.request.urlopen(req, timeout=15).read().decode('utf-8', 'replace')
        out = []
        for row in csv.DictReader(io.StringIO(data)):
            prefix = (row.get('Prefix') or '').strip()
            whois_srv = (row.get('Whois Server') or '').strip()
            if not prefix or not whois_srv or '/' not in prefix:
                continue
            try:
                first = int(prefix.split('/')[0])
                out.append((ipaddress.ip_network('%d.0.0.0/8' % first), whois_srv))
            except ValueError:
                continue
        if out:
            _iana_cache, _iana_ts = out, time.time()
            return out
    except Exception:
        pass
    return _iana_cache  # протухший кеш лучше, чем ничего


def _start_server(ip):
    """Кто отвечает за ip по карте IANA; IPv6 и пустая карта -> IANA."""
    if ':' not in ip:
        m = iana_map()
        if m:
            try:
                addr = ipaddress.ip_address(ip)
                for net, srv in m:
                    if addr in net:
                        return srv
            except ValueError:
                pass
    return IANA_SERVER


def parse_range(s):
    """inetnum/inet6num -> (start, end) либо ip_network, либо None."""
    if not s:
        return None
    s = s.split('#')[0].strip()
    try:
        if '-' in s and '/' not in s:
            a, b = [x.strip() for x in s.split('-', 1)]
            return ipaddress.ip_address(a), ipaddress.ip_address(b)
        return ipaddress.ip_network(s, strict=False)
    except ValueError:
        return None


def range_of(text, ip):
    """Диапазон из ответа, содержащий ip; иначе первый inetnum; None если нет."""
    target = None
    try:
        target = ipaddress.ip_address(ip)
    except ValueError:
        pass
    first = None
    for m in re.finditer(_INETNUM_RE, text, re.M):
        r = parse_range(m.group(1))
        if r is None:
            continue
        try:
            lo, hi = (r[0], r[1]) if isinstance(r, tuple) else (r.network_address, r.broadcast_address)
            if first is None:
                first = (lo, hi)
            if target is not None and lo <= target <= hi:
                return str(lo) + ' - ' + str(hi)
        except Exception:
            continue
    if first:
        return str(first[0]) + ' - ' + str(first[1])
    return None


# --- низкоуровневый клиент ---------------------------------------------------

def query(server, q, port=43):
    """Сырой whois-запрос, одна повторная попытка при сбое сети."""
    for attempt in range(2):
        try:
            with socket.create_connection((server, port), timeout=QUERY_TIMEOUT) as s:
                s.sendall((q + '\r\n').encode('ascii'))
                chunks = []
                total = 0
                while True:
                    data = s.recv(65536)
                    if not data:
                        break
                    chunks.append(data)
                    total += len(data)
                    if total > 256 * 1024:
                        break
                return b''.join(chunks).decode('utf-8', 'replace')
        except Exception:
            if attempt == 0:
                time.sleep(1)
    return ''


def _referral(text):
    """(host, port) из refer:/ReferralServer:; None если нет."""
    m = re.search(_REFER_RE, text, re.M)
    if not m:
        return None
    target = re.sub(r'^(?:r?whois)://', '', m.group(1).strip())
    if ':' in target:
        host, _, port = target.partition(':')
        try:
            return host, int(port)
        except ValueError:
            return host, 43
    return target, 43


def parse_fields(text, ip=None):
    """org / netname / country / abuse / mnt / net_range из whois-текста."""
    org = None
    for pat in _ORG_PATTERNS:
        m = re.search(pat, text, re.M)
        if m:
            org = m.group(1).strip()
            break
    m = re.search(_NETNAME_RE, text, re.M)
    netname = m.group(1).strip() if m else None
    m = re.search(_COUNTRY_RE, text, re.M)
    country = m.group(1).upper() if m else None
    m = re.search(_ABUSE_RE, text)      # RIPE: комментарий «% Abuse contact…»
    abuse = m.group(2) if m else None
    if not abuse:
        m = re.search(r'^(?:OrgAbuseEmail|abuse-mailbox):\s*(\S+@\S+)', text, re.M)
        abuse = m.group(1) if m else None   # ARIN/APNIC: поле объекта
    mnt = None
    m2 = re.search(_MNT_RE, text, re.M)
    if m2:
        mnt = m2.group(1)
    # диапазон: точный для ip -> из abuse-строки RIPE -> первый inetnum
    net_range = range_of(text, ip) if ip else None
    if not net_range and m:
        net_range = m.group(1).strip()
    if not net_range:
        net_range = range_of(text, None)
    return {'org': org, 'netname': netname, 'country': country, 'abuse': abuse,
            'mnt': mnt, 'net_range': net_range}


def lookup(ip):
    """Цепочка: RIR по карте IANA -> refer-обход (до MAX_HOPS).
    Спец-случаи: RIPE org: ORG-XXX -> объект организации (org-name + abuse),
    junk-блок NON-RIPE -> повторный запрос к IANA за рефералом."""
    server, port = _start_server(ip), 43
    fields = {'org': None, 'netname': None, 'country': None, 'abuse': None,
              'mnt': None, 'net_range': None}
    last_raw, last_server = '', None
    for _hop in range(1 + MAX_HOPS):
        text = query(server, ip, port)
        if not text:
            break
        last_raw, last_server = text, server
        fields = parse_fields(text, ip)
        # --- RIPE отдал junk-блок "не наш диапазон": переспрашиваем IANA ---
        if 'NON-RIPE-NCC-MANAGED-ADDRESS-BLOCK' in text:
            iana_text = query(IANA_SERVER, ip, IANA_PORT)
            ref = _referral(iana_text) if iana_text else None
            if ref and ref[0] != server:
                server, port = ref
                time.sleep(POLITE_SLEEP)
                continue
            break
        # --- RIPE: org-id -> объект организации (org-name + abuse) ---
        if fields['org'] and re.match(_ORGID_RE, fields['org']):
            obj = query(server, fields['org'], port)
            if obj:
                f2 = parse_fields(obj, ip)
                if f2['org'] and not re.match(_ORGID_RE, f2['org']):
                    fields['org'] = f2['org']
                if f2['abuse']:
                    fields['abuse'] = f2['abuse']
                time.sleep(POLITE_SLEEP)
        ref = _referral(text)
        if not ref or (fields['org'] and not re.match(_ORGID_RE, fields['org'])):
            break  # некуда идти или имя организации уже есть
        server, port = ref
        time.sleep(POLITE_SLEEP)
    return fields, last_raw, last_server


# --- кеш в БД ----------------------------------------------------------------

def resolve_ip(ip, force=False):
    """Свежая запись whois_cache. force=True — перезапрос несмотря на TTL."""
    conn = db.get_db()
    row = conn.execute('SELECT * FROM whois_cache WHERE ip=?', (ip,)).fetchone()
    if not force and row is not None and row['updated'] and row['updated'] > stale_cutoff():
        return row
    fields, raw, server = lookup(ip)
    if not raw:
        return row if row is not None else None
    conn.execute(
        'INSERT INTO whois_cache(ip, org, netname, country, abuse, net_range, server, raw, updated)'
        ' VALUES(?,?,?,?,?,?,?,?,?)'
        ' ON CONFLICT(ip) DO UPDATE SET org=excluded.org, netname=excluded.netname,'
        ' country=excluded.country, abuse=excluded.abuse, net_range=excluded.net_range,'
        ' server=excluded.server, raw=excluded.raw, updated=excluded.updated',
        (ip, fields.get('org'), fields.get('netname'), fields.get('country'),
         fields.get('abuse'), fields.get('net_range'), server, raw, _now()))
    if fields['org']:
        conn.execute('INSERT INTO ip_info(ip, org_name, updated) VALUES(?,?,?) '
                     'ON CONFLICT(ip) DO UPDATE SET org_name=excluded.org_name',
                     (ip, fields['org'], _now()))
    conn.commit()
    return conn.execute('SELECT * FROM whois_cache WHERE ip=?', (ip,)).fetchone()
