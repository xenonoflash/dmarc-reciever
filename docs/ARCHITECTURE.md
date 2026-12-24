# DMARC Receiver — архитектурное решение (draft 0.1)

Дата: 24.12.2026. Статус: РЕАЛИЗОВАНО (см. README.md). Решения по 20 ответам: свой POP3-сервер (env + веб-настройки), письма удаляются из ящика через 24 ч, доступ без авторизации с опц. IP-allowlist, тёмная тема дефолт, RU/EN флажком, GeoLite2 опционально, алерты — плашка в шапке, доверенные IP/домены кнопкой из карточки источника, retention-чистки записей нет, healthcheck не подключаем, образ локальной сборки, реализация за один заход.

## 1. Цель
Лёгкий приёмник DMARC aggregate-отчётов (RFC 7480/7481) для сети ресторанов:
POP3-ящик → парсинг → SQLite → веб-дашборд с графиками и краткими человеческими
пояснениями. Один Docker-контейнер, минимум зависимостей, без внешних SaaS.

## 2. Почему не готовое
- **parsedmarc** — де-факто стандарт, но тянет Elastic/Mongo + Grafana. Для нашей
  нагрузки (десятки писем в день) — пушка по воробьям.
- **SaaS-диджесты (Postmark DMARC и т.п.)** — rua-отчёты наших доменов уезжают
  третьей стороне. Не наш вариант.
- **Самописный на Python** — ~600-800 строк покрывают 90% реальной потребности,
  полный контроль над данными. Выбираем это.

## 3. Компоненты (один контейнер, два режима внутри)

```
            ┌─────────────────────────── контейнер dmarc-receiver ───────────────────────────┐
            │                                                                                │
 POP3:995 ──┤  poller.py ──► parser.py ──► SQLite /data/dmarc.db                             │
 (TLS)      │  (APScheduler, │  (email→gz/zip│                                              │
            │   интервал env)│   →XML→rows)  │  ┌──────────────┐                            │
            │                └───────────────┼──┤  web.py      │◄── браузер :8080           │
            │                                │  │  FastAPI +   │   (Basic Auth)             │
            │  retention job (ежедневно) ────┘  │  Jinja2 +    │                            │
            │  (чистка старших N дней)          │  Chart.js*   │                            │
            │                                   └──────────────┘                            │
            └────────────────────────────────────────────────────────────────────────────────┘
            volumes: ./data → /data (dmarc.db + raw/ кэш xml)      *Chart.js — локальный файл, без CDN
```

- **poller**: POP3+SSL (poplib), UIDL-дедуп + дедуп по message-id, письма по
  умолчанию НЕ удаляем (исходники остаются в ящике). Кнопка «Забрать сейчас» в UI.
- **parser**: accept валидных aggt-XML (gz/zip, namespaces терпимо, дубли report_id
  молча пропускаем). Мусорные письма — в лог, не в БД.
- **web**: только чтение + страница настроек; Chart.js без CDN.
- **retention**: ежедневная чистка record-уровня старше N дней.

## 4. Схема SQLite (черновик)

```sql
reports(id, report_id UNIQUE, org_name, email, date_begin, date_end,
        policy_domain, policy_p, policy_sp, policy_pct, policy_adkim, policy_aspf, raw_xml)
report_domains(report_id FK, domain, dkim_pass, dkim_fail, spf_pass, spf_fail)
report_records(report_id FK, domain, source_ip, count,
               dkim_result, spf_result, dkim_aligned, spf_aligned,
               header_from, disposition, evaluated_pass, comment)
mailbox_state(uidl UNIQUE, msg_id, filename, parsed_at, status)
settings(key, value)
-- источники = агрегат-запрос по report_records (отдельная таблица не нужна)
```

## 5. Веб-UI (4 страницы)
- **Dashboard**: KPI-карточки (отчётов за период, % pass, % fail, топ-нарушитель),
  стек-график pass/fail по дням (30 дн.), pie типов fail (dkim/spf/оба),
  лента последних отчётов.
- **Источники**: топ IP (count, % pass, последний визит, RDNS если включён).
- **Отчёты**: таблица → drill-down карточка с человеческим разбором.
- **Настройки**: ящик (host/port/user/pass), интервал, retention, тест подключения.

Карта «сухое поле → человеческая фраза» (ядро «понятных объяснений»):

| Поле/паттерн                                | Пояснение в UI |
|---------------------------------------------|----------------|
| evaluated=pass                              | «Письмо прошло проверку DMARC — это точно мы» |
| fail + ip не наш + header_from наш домен    | «Возможный спуфинг: кто-то шлёт от нашего имени, подписи не наши» |
| fail, но IP известного сервиса (рассылки/биллинг) | «Сторонний сервис шлёт от нашего имени без выравнивания — завести SPF/DKIM или маскировать From» |
| dkim fail при spf pass (или наоборот)       | «Частично выровнено: один механизм проходит» |
| policy pct<100                              | «Политика применяется к X% писем (постепенное ужесточение)» |
| p=none / quarantine / reject                | «Текущая политика домена: …» |

## 6. Docker (черновик compose)

```yaml
services:
  dmarc-receiver:
    build: .
    restart: unless-stopped
    ports: ["8080:8080"]
    environment:
      POP3_HOST: ""          # заполнит .env
      POP3_PORT: 995
      POP3_USER: ""
      POP3_PASS: ""
      POLL_INTERVAL_H: "6"
      RETENTION_DAYS: "180"
      UI_PASS: ""            # Basic Auth
      ENABLE_RDNS: "1"
      RAW_CACHE_LIMIT_MB: "30"
    volumes: ["./data:/data"]
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request as u;u.urlopen('http://127.0.0.1:8080/health')"]
      interval: 60s
```

## 7. Что НЕ делаем (вырезано сознательно)
- IMAP/SMTP-приём (только POP3 — по ТЗ), rsyslog/syslog-интеграция.
- ELK / Prometheus / Grafana, REST API наружу, мультиюзер/LDAP, i18n, CDN-зависимости.
- Postgres/MySQL — только SQLite (WAL, одного файла хватает с запасом).
- Обогащение через внешние whois-API — максимум локальный RDNS, GeoLite2 — под вопросом (Q10).

## 8. Опции под вопросом (решат ответы 6/10/11/12)
- Telegram/webhook-алерты (всплеск fail, новый IP) — каркас опцией, выкл по умолчанию.
- GeoLite2-страна для источников (+60 МБ базы) — только если попросят.
- Раздел «Рекомендации» (вердикт «можно поднимать p=quarantine» и т.п.).

## 9. Риски / замечания
- Провайдеры присылают отчёты с вариациями схем — парсер делаем толерантным
  (namespaces, отсутствие необязательных полей), непарсимое кладём в raw/ и лог.
- POP3 у некоторых провайдеров режет большие письма — контроль при тесте Q1.
- SQLite: включить WAL; объём при 5 доменах ≈ единицы МБ/месяц — не проблема.

## 10. Этапы реализации (делегирование субагентам)
1. **agent-schema**: schema.sql, init_db.py, WAL.        → /home/user/dmarc-reciever/
2. **agent-parser**: parser.py + 6-8 тестовых XML-фикстур (Google, Яндекс, Mail.ru, битые).
3. **agent-poller**: poller.py (POP3, UIDL-дедуп, интервал, fetch-now API).
4. **agent-web**: web.py + шаблоны + локальный Chart.js + пояснения из §5.
5. **agent-tester**: e2e на фикстурах (без реального ящика), сборка docker build.
6. **agent-docs**: README + .env.example + мануал в Notes.
