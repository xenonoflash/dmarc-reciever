"""Доверенность: IP / подсети (CIDR) / домены отправителей в одном месте."""
import ipaddress


def trusted_data(conn):
    """(set_ips, set_domains, [networks], set_rdns) из таблицы trusted."""
    ips, doms, nets, rdns = set(), set(), [], set()
    for r in conn.execute('SELECT kind, value, cidr FROM trusted'):
        if r['kind'] == 'ip':
            ips.add(r['value'])
        elif r['kind'] == 'domain':
            doms.add(r['value'].lower())
        elif r['kind'] == 'cidr':
            for part in (r['cidr'] or r['value'] or '').split(','):
                try:
                    nets.append(ipaddress.ip_network(part.strip(), strict=False))
                except ValueError:
                    pass
        elif r['kind'] == 'rdns':
            rdns.add(r['value'].lower())
    return ips, doms, nets, rdns


def is_trusted_ip(ip, ips=frozenset(), nets=()):
    """IP доверен явно или попадает в доверенную подсеть."""
    if ip in ips:
        return True
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in n for n in nets)


def normalize_cidr(value):
    """'185.231.50.0 - 185.231.51.255' или '10.0.0.0/8' -> (value, cidr_str) либо None."""
    value = (value or '').strip()
    if not value:
        return None
    try:
        if ' - ' in value:
            lo, hi = value.split(' - ', 1)
            nets = list(ipaddress.summarize_address_range(
                ipaddress.ip_address(lo.strip()), ipaddress.ip_address(hi.strip())))
            return value, ','.join(str(n) for n in nets)
        net = ipaddress.ip_network(value, strict=False)
        return str(net), str(net)
    except ValueError:
        return None


_RDN_DIGITS = __import__('re').compile(r'^\d+$')


def rdn_domain(rdn, min_keep=2):
    """RDNS -> домен группировки: отбрасываем имя хоста (первое звено),
    затем числовые звенья (IP-цепочки), всегда оставляя >= min_keep звеньев.
    Примеры: myyp51.sndsy.ru -> sndsy.ru; 109.205.192.191.static.ryamer.net ->
    static.ryamer.net; sec.pri.test.com -> pri.test.com."""
    parts = [p for p in (rdn or '').strip('.').split('.') if p]
    if len(parts) <= min_keep:
        return rdn or ''
    parts = parts[1:]
    while len(parts) > min_keep and _RDN_DIGITS.match(parts[0]):
        parts = parts[1:]
    return '.'.join(parts)
