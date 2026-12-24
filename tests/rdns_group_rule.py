#!/usr/bin/env python3
"""Правило «RDNS -> домен группировки»: все примеры пользователя + живые данные прода.
Правило: отбрасываем первое звено; затем продолжаем отбрасывать ЧИСЛОВЫЕ звенья
(IP-цепочки вида 109.205.192.191), но всегда оставляем >= 2 звеньев."""
import re

_NOISE_DIGITS = re.compile(r'^\d+$')


def rdn_group_domain(rdn, min_keep=2):
    parts = [p for p in (rdn or '').strip('.').split('.') if p]
    if len(parts) <= min_keep:
        return rdn
    parts = parts[1:]  # первое слово до точки — имя хоста, отбрасываем
    while len(parts) > min_keep and _NOISE_DIGITS.match(parts[0]):
        parts = parts[1:]  # числовые цепочки тоже мусор
    return '.'.join(parts)


# примеры из ТЗ пользователя
USER_CASES = [
    ('myyp51.sndsy.ru', 'sndsy.ru'),
    ('90-182-147-170.rcp.o2.cz', 'rcp.o2.cz'),
    ('vps2429389.trouble-free.net', 'trouble-free.net'),
    ('h109-187-75-158.dyn.bashtel.ru', 'dyn.bashtel.ru'),
    ('test.com', 'test.com'),
    ('pri.test.com', 'test.com'),
    ('sec.pri.test.com', 'pri.test.com'),
]
# живые данные прода (сложные случаи)
LIVE_CASES = [
    ('vps-d44c4adb.vps.ovh.net', 'vps.ovh.net'),
    ('mail.denisivanov.ru', 'denisivanov.ru'),
    ('ba-e.cloudflare-email.net', 'cloudflare-email.net'),
    ('102-36-78-246.clearaccess.co.za', 'clearaccess.co.za'),
    ('107-172-234-212-host.colocrossing.com', 'colocrossing.com'),
    ('109.205.192.191.static.ryamer.net', 'static.ryamer.net'),
    ('gponuser38232-147.wateen.net', 'wateen.net'),
    ('static.vnpt.vn', 'vnpt.vn'),
    ('static-tosham.160.191.136.182.tosham-telecom', '182.tosham-telecom'),
    ('undefined.hostname.localhost', 'hostname.localhost'),
    ('static-181-143-59-140.une.net.co', 'une.net.co'),
    ('hip.us-east-1.ibcs', 'us-east-1.ibcs'),
    ('196-210-48-12.ftth.web.africa', 'ftth.web.africa'),
    ('196-251-222-74.as37403.joburg', 'as37403.joburg'),
    ('katsi50.sndsy.ru', 'sndsy.ru'),
    ('mail.google.com', 'google.com'),
    ('wb-in-f27.1e100.net', '1e100.net'),
    ('adsl-2-3-4.dynamic.orangewe.com', 'dynamic.orangewe.com'),
    ('server1.mymailprovider.co.uk', 'mymailprovider.co.uk'),
]

ok = True
for label, cases in (('ПОЛЬЗОВАТЕЛЬ', USER_CASES), ('ЖИВЫЕ ДАННЫЕ', LIVE_CASES)):
    print('---', label)
    for rdn, expected in cases:
        got = rdn_group_domain(rdn)
        mark = 'OK ' if got == expected else 'X  '
        if got != expected:
            ok = False
        print('%s %-46s -> %s' % (mark, rdn, got))

print('\nИТОГ:', 'ПРАВИЛО СОГЛАСОВАНО' if ok else 'ЕСТЬ РАСХОЖДЕНИЯ')
raise SystemExit(0 if ok else 1)
