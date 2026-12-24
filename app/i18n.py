"""Словарь интерфейса ru/en + правила «человеческих пояснений» и «Рекомендаций»."""

I18N = {
    'ru': {
        'title': 'DMARC Приёмник', 'dashboard': 'Дашборд', 'sources': 'Источники',
        'reports': 'Отчёты', 'settings': 'Настройки', 'recommendations': 'Рекомендации',
        'period': 'Период', 'days7': '7 дней', 'days30': '30 дней', 'days90': '90 дней',
        'fetch_now': 'Забрать сейчас', 'fetching': 'Забираю...', 'saved': 'Сохранено',
        'kpi_messages': 'Писем в отчётах', 'kpi_reports': 'Отчётов', 'kpi_pass': 'Проходят DMARC',
        'kpi_fail': 'Не проходят', 'kpi_top_offender': 'Топ-нарушитель',
        'chart_daily': 'DMARC по дням (pass / fail)', 'chart_fail_types': 'Типы неудач',
        'chart_orgs': 'Кто присылает отчёты', 'chart_top_ips': 'Топ источников по объёму',
        'chart_hourly': 'Активность по часам суток', 'chart_disposition': 'Что с письмами делали',
        'chart_policy': 'Политики доменов', 'chart_alignment': 'Механизмы: DKIM vs SPF',
        'chart_new_sources': 'Новые источники по дням', 'chart_delivery_share': 'Источники по RDNS-группам (pass/fail)',
        'chart_report_volume': 'Поступление отчётов по дням',
        'chart_chartjs_placeholder': 'Chart.js (локальный, без CDN)',
        'legend_pass': 'pass', 'legend_fail': 'fail',
        'fail_dkim_spf': 'DKIM и SPF fail', 'fail_spf_only': 'только SPF fail',
        'fail_dkim_only': 'только DKIM fail',
        'sources_ip': 'IP / хост', 'sources_org': 'Организация', 'sources_country': 'Страна', 'sources_msgs': 'Писем',
        'src_title': 'Источник', 'src_card': 'Карточка IP', 'src_org': 'Организация (whois)',
        'src_netname': 'Сеть (netname)', 'src_abuse': 'Abuse-контакт', 'src_server': 'Whois-сервер',
        'src_updated': 'Whois обновлён', 'src_refresh': 'Обновить whois', 'src_raw': 'Полный ответ whois',
        'src_first': 'Первое появление', 'src_last': 'Последнее появление',
        'src_dmarc': 'DMARC-статистика', 'src_hfrom': 'Домены From',
        'src_filter': 'Фильтр (подстрока)', 'src_group_by': 'Группировать по подсетям',
        'src_trust_add': 'Добавить в доверенные',
        'set_our': 'Наш домен', 'set_our_domain': 'Домен (один контейнер = один домен)',
        'jobs_title': 'История фоновых заданий', 'jobs_type': 'Задание', 'jobs_detail': 'Что произошло',
        'src_wait': 'Whois запрашивается фоново — обновите страницу через минуту или нажмите «Обновить whois».',
        'src_groups': 'Группы источников (по RDNS)', 'src_singles': 'Отдельные источники',
        'src_range': 'Подсеть (inetnum)', 'src_rdns': 'RDNS', 'src_netname': 'Сеть (netname)', 'src_ips': 'IP-адресов',
        'src_trust_net': 'В доверенные (вся подсеть)', 'src_net_badge': 'подсеть в доверенных',
        'src_trust_rdns': 'В доверенные (вся группа RDNS)', 'src_rdns_badge': 'группа RDNS доверена',
        'src_grp_trusted': 'Вся группа доверена', 'src_untrust_confirm': 'Убрать из доверенных?',
        'src_hint_groups': 'IP сгруппированы по диапазонам whois: клик по группе раскрывает входящие в неё адреса',
        'sources_passrate': '% pass', 'sources_last': 'Последний раз', 'sources_status': 'Статус',
        'sources_trust_add': 'В доверенные', 'sources_trusted': 'доверенный',
        'sources_trust_remove': 'Убрать из доверенных', 'sources_note': 'Заметка (необязательно)',
        'reports_table_date': 'Окно отчёта', 'reports_org': 'Кто прислал', 'reports_domain': 'Домен',
        'reports_msgs': 'Писем', 'reports_passrate': '% pass', 'reports_policy': 'Политика',
        'details': 'Детали', 'details_no_records': 'Нет записей',
        'set_pop3': 'Почтовый ящик (POP3)', 'set_host': 'Сервер', 'set_port': 'Порт',
        'set_tls': 'TLS', 'set_user': 'Логин', 'set_pass': 'Пароль',
        'set_poll': 'Интервал опроса, мин', 'set_delh': 'Удалять письма через, ч',
        'set_rdns': 'RDNS-резолв источников', 'set_geoip': 'Путь к GeoLite2-Country (.mmdb)',
        'set_test': 'Проверить POP3', 'set_save': 'Сохранить',
        'set_env_note': 'Почтовый ящик, наш домен и GeoIP настраиваются в .env (см. .env.example).',
        'set_test_ok': 'Подключение OK, писем в ящике: {n}', 'set_test_fail': 'Ошибка: {e}',
        'alert_none': 'Новых уведомлений нет', 'alert_unread': 'Уведомления',
        'alert_mark_read': 'Отметить прочитанным', 'alert_read_all': 'Прочитать все',
        'rec_title': 'Рекомендации по политике DMARC',
        'rec_empty': 'Данных пока мало — рекомендации появятся после первых отчётов.',
        'theme': 'Тема', 'lang': 'Язык', 'no_data': 'Нет данных за период',
        'ip_detail_note': 'Нажмите на строку для деталей источника',
    },
    'en': {
        'title': 'DMARC Receiver', 'dashboard': 'Dashboard', 'sources': 'Sources',
        'reports': 'Reports', 'settings': 'Settings', 'recommendations': 'Recommendations',
        'period': 'Period', 'days7': '7 days', 'days30': '30 days', 'days90': '90 days',
        'fetch_now': 'Fetch now', 'fetching': 'Fetching...', 'saved': 'Saved',
        'kpi_messages': 'Messages reported', 'kpi_reports': 'Reports', 'kpi_pass': 'Pass DMARC',
        'kpi_fail': 'Fail', 'kpi_top_offender': 'Top offender',
        'chart_daily': 'DMARC by day (pass / fail)', 'chart_fail_types': 'Failure types',
        'chart_orgs': 'Report senders', 'chart_top_ips': 'Top sources by volume',
        'chart_hourly': 'Activity by hour of day', 'chart_disposition': 'Disposition applied',
        'chart_policy': 'Domain policies', 'chart_alignment': 'Mechanisms: DKIM vs SPF',
        'chart_new_sources': 'New sources per day', 'chart_delivery_share': 'Sources by RDNS groups (pass/fail)',
        'chart_report_volume': 'Report volume per day',
        'chart_chartjs_placeholder': 'Chart.js (local, no CDN)',
        'legend_pass': 'pass', 'legend_fail': 'fail',
        'fail_dkim_spf': 'DKIM and SPF fail', 'fail_spf_only': 'SPF fail only',
        'fail_dkim_only': 'DKIM fail only',
        'sources_ip': 'IP / host', 'sources_org': 'Organization', 'sources_country': 'Country', 'sources_msgs': 'Messages',
        'src_title': 'Source', 'src_card': 'IP details', 'src_org': 'Organization (whois)',
        'src_netname': 'Network (netname)', 'src_abuse': 'Abuse contact', 'src_server': 'Whois server',
        'src_updated': 'Whois updated', 'src_refresh': 'Refresh whois', 'src_raw': 'Full whois reply',
        'src_first': 'First seen', 'src_last': 'Last seen',
        'src_dmarc': 'DMARC stats', 'src_hfrom': 'From domains',
        'src_filter': 'Filter (substring)', 'src_group_by': 'Group by network ranges',
        'src_trust_add': 'Add to trusted',
        'set_our': 'Our domain', 'set_our_domain': 'Domain (one container = one domain)',
        'jobs_title': 'Background jobs history', 'jobs_type': 'Job', 'jobs_detail': 'What happened',
        'src_wait': 'Whois lookup is running in background — reload in a minute or press «Refresh whois».',
        'src_groups': 'Source groups (by RDNS)', 'src_singles': 'Individual sources',
        'src_range': 'Network range (inetnum)', 'src_rdns': 'RDNS', 'src_netname': 'Network (netname)', 'src_ips': 'IPs',
        'src_trust_net': 'Trust (whole range)', 'src_net_badge': 'range trusted',
        'src_trust_rdns': 'Trust (whole RDNS group)', 'src_rdns_badge': 'RDNS group trusted',
        'src_grp_trusted': 'Whole group trusted', 'src_untrust_confirm': 'Remove from trusted?',
        'src_hint_groups': 'IPs are grouped by whois ranges: click a group to expand its addresses',
        'sources_passrate': '% pass', 'sources_last': 'Last seen', 'sources_status': 'Status',
        'sources_trust_add': 'Trust', 'sources_trusted': 'trusted',
        'sources_trust_remove': 'Remove from trusted', 'sources_note': 'Note (optional)',
        'reports_table_date': 'Report window', 'reports_org': 'Sender', 'reports_domain': 'Domain',
        'reports_msgs': 'Messages', 'reports_passrate': '% pass', 'reports_policy': 'Policy',
        'details': 'Details', 'details_no_records': 'No records',
        'set_pop3': 'Mailbox (POP3)', 'set_host': 'Server', 'set_port': 'Port',
        'set_tls': 'TLS', 'set_user': 'Login', 'set_pass': 'Password',
        'set_poll': 'Poll interval, min', 'set_delh': 'Delete mail after, h',
        'set_rdns': 'Resolve source RDNS', 'set_geoip': 'GeoLite2-Country path (.mmdb)',
        'set_test': 'Test POP3', 'set_save': 'Save',
        'set_env_note': 'Mailbox, our domain and GeoIP are configured via .env (see .env.example).',
        'set_test_ok': 'OK, {n} messages in mailbox', 'set_test_fail': 'Error: {e}',
        'alert_none': 'No new notifications', 'alert_unread': 'Notifications',
        'alert_mark_read': 'Mark read', 'alert_read_all': 'Mark all read',
        'rec_title': 'DMARC policy recommendations',
        'rec_empty': 'Not enough data yet — recommendations appear after the first reports.',
        'theme': 'Theme', 'lang': 'Language', 'no_data': 'No data for the period',
        'ip_detail_note': 'Click a row for source details',
    },
}


def t(lang: str, key: str) -> str:
    return I18N.get(lang, I18N['ru']).get(key, key)


# --- человеческие пояснения (карта «сухое поле -> фраза») --------------------

def explain_record(lang, rec, trusted_ips=frozenset(), trusted_domains=frozenset()):
    """(фраза, css-класс) для одной записи отчёта."""
    ru = lang != 'en'
    ip = rec['source_ip']
    hfrom = (rec['header_from'] or '').lower()
    trusted = ip in trusted_ips or hfrom in trusted_domains
    if rec['evaluated']:
        if trusted:
            return (ru and 'Наш доверенный источник — всё в порядке'
                    or 'Trusted source — all good'), 'ok'
        return (ru and 'Письмо прошло проверку DMARC — подписи/SPF сошлись с доменом'
                or 'Message passed DMARC — alignment OK'), 'ok'
    # fail-ветки
    if not trusted and hfrom:
        if rec['disposition'] in ('reject', 'quarantine'):
            return (ru and 'Спуфинг: чужой сервер шёл от имени %s — письмо отклонено/карантин' % hfrom
                    or 'Spoofing: unknown server sent as %s — rejected/quarantined' % hfrom), 'bad'
        return (ru and 'Чужой сервер шлёт от имени %s без наших подписей — проверьте, легитимен ли сервис' % hfrom
                or 'Unknown server sends as %s without our signatures — verify the service' % hfrom), 'warn'
    if trusted:
        return (ru and 'Доверенный сервис не проходит выравнивание — настройте SPF/DKIM для него'
                or 'Trusted service fails alignment — configure SPF/DKIM for it'), 'warn'
    return (ru and 'DMARC не пройден' or 'DMARC failed'), 'warn'


def explain_policy(lang, p, pct):
    """Человеческое описание политики домена."""
    ru = lang != 'en'
    names = {'none': (ru and 'мониторинг (письма не блокируются)' or 'monitor (no blocking)'),
             'quarantine': (ru and 'карантин (спам-папка)' or 'quarantine (spam folder)'),
             'reject': (ru and 'отклонение (письмо отбрасывается)' or 'reject (message dropped)')}
    base = names.get(p, p or '?')
    pct_part = ''
    if pct is not None and pct < 100:
        pct_part = (ru and ', применяется к %d%% писем' % pct or ', applied to %d%% of mail' % pct)
    return (ru and 'Политика: %s%s' % (base, pct_part)
            or 'Policy: %s%s' % (base, pct_part))


# --- «Рекомендации» ----------------------------------------------------------

def recommendations(lang):
    """Вердикты по доменам на основе 90-дневной статистики."""
    ru = lang != 'en'
    from . import db
    conn = db.get_db()
    out = []
    rows = conn.execute(
        "SELECT r.policy_domain AS d, r.policy_p AS p, "
        "SUM(rr.count) AS total, SUM(rr.evaluated) AS passed "
        "FROM reports r JOIN report_records rr ON rr.report_id = r.id "
        "WHERE r.date_end >= datetime('now', '-90 days') "
        "GROUP BY r.policy_domain, r.policy_p").fetchall()
    domains = {}
    for r in rows:
        d = domains.setdefault(r['d'], {'total': 0, 'passed': 0, 'p': r['p']})
        d['total'] += r['total']
        d['passed'] += r['passed']
    for d, v in sorted(domains.items()):
        rate = 100 * v['passed'] / v['total'] if v['total'] else 0
        if v['p'] == 'none' and rate >= 95 and v['total'] >= 1000:
            out.append((ru and '✅ %s: %.1f%% писем проходят DMARC (%d шт.) — можно поднимать p=quarantine'
                        or '✅ %s: %.1f%% messages pass DMARC (%d) — safe to move to p=quarantine') % (d, rate, v['total']))
        elif v['p'] == 'none':
            out.append((ru and '⏳ %s: %.1f%% pass (%d шт.) — остаёмся на p=none, есть незнакомые источники'
                        or '⏳ %s: %.1f%% pass (%d) — stay at p=none, unknown sources exist') % (d, rate, v['total']))
        elif v['p'] == 'quarantine' and rate >= 98 and v['total'] >= 1000:
            out.append((ru and '✅ %s: %.1f%% pass на карантине — можно поднимать p=reject'
                        or '✅ %s: %.1f%% pass at quarantine — safe to move to p=reject') % (d, rate))
        elif v['p'] == 'reject':
            out.append((ru and '🔒 %s: политика p=reject, %.1f%% pass — политика работает'
                        or '🔒 %s: p=reject policy, %.1f%% pass — working as intended') % (d, rate))
    if not out:
        out.append(ru and 'Данных пока мало — рекомендации появятся после первых отчётов.'
                   or 'Not enough data yet — recommendations appear after the first reports.')
    return out
