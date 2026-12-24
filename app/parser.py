"""Парсер DMARC aggregate-отчётов (RFC 7489) -> строки в SQLite.
Толерантен к namespace-вариациям: все поиски через wildcard '{*}'.
Писмо -> MIME -> вложения (gz/zip/xml) -> XML -> БД.
"""
import base64
import email
import email.header
import gzip
import io
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone

from . import db


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _text(el, tag):
    """Текст дочернего узла по local-name (namespace любой). None если нет."""
    if el is None:
        return None
    sub = el.find('{*}' + tag)
    return sub.text.strip() if sub is not None and sub.text else None


def _int_or_none(val):
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return None


# --- распаковка контейнеров -------------------------------------------------

def decompress(data: bytes):
    """Возвращает ('xml'|'gz'|'zip', bytes/None). Загадка исходника не важна."""
    if data[:2] == b'\x1f\x8b':
        return 'gz', gzip.decompress(data)
    if data[:2] == b'PK':
        return 'zip', None
    if data.lstrip()[:5] == b'<?xml' or data.lstrip()[:8] == b'<feedback':
        return 'xml', data
    return 'bin', None


def extract_report_payloads(raw_msg: bytes):
    """Из письма собираем кандидатов на DMARC-отчёт: [(имя, bytes), ...].
    Берём вложения и base64-тело без multipart (так шлёт часть серверов)."""
    msg = email.message_from_bytes(raw_msg)
    out = []
    if msg.is_multipart():
        for part in msg.walk():
            fn = part.get_filename()
            if fn:
                fn = (email.header.decode_header(fn)[0][0]
                      if not isinstance(email.header.decode_header(fn)[0][0], str)
                      else email.header.decode_header(fn)[0][0])
            ctype = (part.get_content_type() or '').lower()
            if fn or ctype in ('application/zip', 'application/gzip', 'application/x-gzip',
                               'application/xml', 'text/xml', 'application/octet-stream'):
                payload = part.get_payload(decode=True)
                if payload and len(payload) > 40:
                    out.append((fn or 'attachment', payload))
    else:
        payload = msg.get_payload(decode=True)
        if payload and len(payload) > 40:
            out.append((msg.get_filename() or 'body', payload))
    return out


# --- разбор XML --------------------------------------------------------------

def parse_xml(data: bytes) -> dict:
    """XML -> dict отчёта. ValueError = это не DMARC report."""
    root = ET.fromstring(data)
    if root.tag.split('}')[-1] != 'feedback':
        raise ValueError('корневой узел не <feedback>')

    meta = root.find('{*}report_metadata')
    if meta is None:
        raise ValueError('нет report_metadata')
    rep_id = _text(meta, 'report_id') or _text(meta, 'timestamp_range') or ''
    if not rep_id:
        raise ValueError('нет report_id')

    rng = meta.find('{*}date_range')
    begin = _int_or_none(_text(rng, 'begin')) if rng is not None else None
    end = _int_or_none(_text(rng, 'end')) if rng is not None else None

    pol = root.find('{*}policy_published')
    policy = {
        'domain': _text(pol, 'domain') if pol is not None else None,
        'p': _text(pol, 'p') if pol is not None else None,
        'sp': _text(pol, 'sp') if pol is not None else None,
        'pct': _int_or_none(_text(pol, 'pct')) if pol is not None else None,
        'adkim': _text(pol, 'adkim') if pol is not None else None,
        'aspf': _text(pol, 'aspf') if pol is not None else None,
    }

    records = []
    for row in root.findall('{*}record'):
        pe = row.find('{*}row/{*}policy_evaluated')
        disp = _text(pe, 'disposition') if pe is not None else None
        dkim_eval = (_text(pe, 'dkim') == 'pass') if pe is not None else False
        spf_eval = (_text(pe, 'spf') == 'pass') if pe is not None else False

        # сырые результаты подписей из auth_results (без учёта выравнивания)
        ar = row.find('{*}auth_results')
        dkim_raw, spf_raw = None, None
        dkim_domain = dkim_selector = spf_domain = None
        if ar is not None:
            for d in ar.findall('{*}dkim'):
                if _text(d, 'result') and dkim_raw is None:
                    dkim_raw = _text(d, 'result')
                    dkim_domain, dkim_selector = _text(d, 'domain'), _text(d, 'selector')
            for s in ar.findall('{*}spf'):
                if _text(s, 'result') and spf_raw is None:
                    spf_raw = _text(s, 'result')
                    spf_domain = _text(s, 'domain')

        ident = row.find('{*}identifiers')
        records.append({
            'source_ip': _text(row.find('{*}row'), 'source_ip'),
            'count': _int_or_none(_text(row.find('{*}row'), 'count')) or 0,
            'dkim_pass': int(dkim_eval), 'spf_pass': int(spf_eval),
            'dkim_raw': dkim_raw, 'spf_raw': spf_raw,
            'disposition': disp,
            'header_from': _text(ident, 'header_from') if ident is not None else None,
            'envelope_from': _text(ident, 'envelope_from') if ident is not None else None,
            'spf_domain': spf_domain, 'dkim_domain': dkim_domain,
            'dkim_selector': dkim_selector,
            'evaluated': int(dkim_eval or spf_eval),
        })

    return {
        'report_id': rep_id,
        'org_name': _text(meta, 'org_name'),
        'email': _text(meta, 'email'),
        'date_begin': datetime.fromtimestamp(begin, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') if begin else None,
        'date_end': datetime.fromtimestamp(end, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') if end else None,
        'policy': policy,
        'records': records,
    }


# --- сохранение в БД ---------------------------------------------------------

def _safe_name(s: str) -> str:
    return re.sub(r'[^A-Za-z0-9._-]', '_', (s or ''))[-64:] or 'unknown'


def ingest_payload(data: bytes) -> str:
    """Один контейнер (gz/zip/xml) -> отчёт в БД. Возвращает parsed|duplicate|skipped."""
    kind, content = decompress(data)
    candidates = [content]
    if kind == 'zip':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                candidates = [zf.read(n) for n in zf.namelist() if n.lower().endswith('.xml')]
        except zipfile.BadZipFile:
            return 'skipped'
    for blob in candidates:
        if not blob:
            continue
        try:
            rep = parse_xml(blob)
        except (ValueError, ET.ParseError):
            continue
        return _save(rep, blob)
    return 'skipped'


def _save(rep: dict, xml_bytes: bytes) -> str:
    conn = db.get_db()
    raw_name = '%s_%s.xml.gz' % (time.strftime('%Y%m%d'), _safe_name(rep['report_id']))
    with open(config_raw_path(raw_name), 'wb') as fh:
        fh.write(gzip.compress(xml_bytes))

    cur = conn.execute(
        'INSERT OR IGNORE INTO reports(report_id, org_name, email, date_begin, date_end,'
        ' policy_domain, policy_p, policy_sp, policy_pct, policy_adkim, policy_aspf,'
        ' raw_file, fetched_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (rep['report_id'], rep['org_name'], rep['email'], rep['date_begin'], rep['date_end'],
         rep['policy']['domain'], rep['policy']['p'], rep['policy']['sp'], rep['policy']['pct'],
         rep['policy']['adkim'], rep['policy']['aspf'], raw_name, _now()))
    if cur.rowcount == 0:
        return 'duplicate'  # отчёт уже есть: пропускаем молча

    rid = conn.execute('SELECT id FROM reports WHERE report_id=?', (rep['report_id'],)).fetchone()[0]
    conn.executemany(
        'INSERT INTO report_records(report_id, source_ip, count, dkim_pass, spf_pass,'
        ' dkim_raw, spf_raw, disposition, header_from, envelope_from, spf_domain,'
        ' dkim_domain, dkim_selector, evaluated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        [(rid, r['source_ip'], r['count'], r['dkim_pass'], r['spf_pass'], r['dkim_raw'],
          r['spf_raw'], r['disposition'], r['header_from'], r['envelope_from'],
          r['spf_domain'], r['dkim_domain'], r['dkim_selector'], r['evaluated'])
         for r in rep['records']])
    conn.commit()
    return 'parsed'


def config_raw_path(name: str):
    from . import config
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    return config.RAW_DIR / name


def ingest_message(raw_msg: bytes) -> str:
    """Письмо целиком: перебираем кандидатов, первый валидный отчёт побеждает."""
    for _name, payload in extract_report_payloads(raw_msg):
        status = ingest_payload(payload)
        if status in ('parsed', 'duplicate'):
            return status
    return 'skipped'
