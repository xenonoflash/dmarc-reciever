# DMARC Receiver

Лёгкий приёмник DMARC aggregate-отчётов (RFC 7489): POP3-ящик → парсинг → SQLite →
веб-дашборд с графиками и человеческими пояснениями. Один Docker-контейнер,
без внешних SaaS, Chart.js вшит локально — работает в закрытом контуре.

![stack](https://img.shields.io/badge/python-3.12-blue) ![license](https://img.shields.io/badge/license-MIT-green) ![db](https://img.shields.io/badge/db-SQLite%20WAL-orange)

## Возможности

- **Сбор**: POP3 (SSL / STARTTLS / plain), дедуп по UIDL и report_id, письма удаляются из ящика через N часов после обработки (по умолчанию 24 ч)
- **Парсинг**: толерантный XML-парсер (namespace-вариации RIPE-вендоров, gz/zip/plain), битые письма сохраняются в `data/raw/` для разбора
- **Дашборд**: KPI (писем / отчётов / %pass / fail) + 9 графиков — pass/fail по дням, типы неудач, кто присылает отчёты, топ источников, активность по часам, disposition, политики доменов, DKIM vs SPF, поступление отчётов
- **Источники**: единая таблица с сортировкой по любой колонке, фильтром и группировкой по RDNS-доменам; whois-обогащение (организация, netname, abuse, диапазон сети), GeoIP (GeoLite2, опционально), RDNS
- **Доверенные**: IP / подсети (CIDR) / RDNS-группы целиком; доверенная группа гасит алерты по всем её IP
- **Алерты**: плашка в шапке — новый незнакомый IP, всплеск fail >20% за сутки (≥100 писем), политика всё ещё p=none
- **Рекомендации**: когда pass ≥95% и ≥1000 писем — подсказка поднять p=quarantine → p=reject
- **История фоновых заданий**: сбор, whois, чистки, алерты — страница `/jobs`
- **UI**: тёмная/светлая тема, RU/EN (переключение флажком, дефолт — `DEFAULT_LANG` в .env), без CDN
- **Концепция**: один домен = один контейнер; на одном хосте можно поднять несколько контейнеров, каждый ведёт свой домен

## Быстрый старт

```bash
git clone https://github.com/xenonoflash/dmarc-reciever.git
cd dmarc-reciever
cp .env.example .env      # заполнить POP3_HOST / POP3_PORT / POP3_TLS / POP3_USER / POP3_PASS
docker compose up -d --build
```

Веб: `http://<сервер>:8080` (порт — `UI_PORT` в `.env`).

## Настройка DNS

На каждом почтовом домене:

```
_dmarc.example.ru.  IN TXT  "v=DMARC1; p=none; rua=mailto:dmarc@example.com; pct=100"
```

`rua` — адрес собирающего ящика. Первые отчёты придут через 24–72 часа.

## Конфигурация (.env)

Все настройки — в `.env` (см. `.env.example`). Ключевые:

| Переменная | По умолчанию | Описание |
|---|---|---|
| `UI_PORT` | 8080 | внешний порт веб-морды |
| `ALLOWED_IPS` | *(пусто = всем)* | IP/CIDR через запятую; иначе закрывайте порт фаерволом |
| `POP3_HOST/PORT/TLS/USER/PASS` | — | ящик для rua-отчётов; TLS: ssl / starttls / none |
| `OUR_DOMAIN` | — | ваш домен; исключается из алертов |
| `POLL_INTERVAL_MIN` | 60 | интервал опроса ящика |
| `MAIL_DELETE_AFTER_H` | 24 | удалять письма из ящика через N часов |
| `RDNS_ENABLED` | 1 | RDNS-резолв источников |
| `GEOIP_DB` | /app/geoip/GeoLite2-Country.mmdb | путь к базе (пусто = без GeoIP) |
| `DEFAULT_LANG` | ru | язык интерфейса (ru / en) |

В веб-морде правятся только: интервал опроса, срок удаления писем, RDNS-вкл/выкл + кнопка «Проверить POP3».

## GeoIP (опционально)

1. Бесплатная учётка на maxmind.com → GeoLite2-Country (формат `.mmdb`).
2. Положить файл в `./geoip/GeoLite2-Country.mmdb` (mount каталога уже в compose).
3. `docker compose up -d --build`.

Без базы всё работает — просто колонка страны пустая (страна всё равно подтягивается из whois).

## Whois-обогащение

Фоновый поток резолвит организацию / netname / abuse / диапазон сети для каждого IP-источника
(порт 43, маппинг IANA→RIR из официального CSV, refer-цепочка как fallback, RIPE org-id → org-name).
Кеш в БД, TTL 30 дней, принудительное обновление кнопкой в карточке IP.
Организация определяется приоритетом: `org-name` → `OrgName` → `organization` → `owner` → `mnt-by`.

## Тесты

```bash
python3 tests/test_parser.py        # парсер: Яндекс/Microsoft/битые/gz/zip/MIME, дедуп
python3 tests/test_poller.py        # POP3-сборщик на встроенном эмуляторе сервера
python3 tests/test_web.py           # e2e страниц: язык/тема/trust/алерты/raw-download
python3 tests/test_whois.py         # whois-клиент (живые RIR-запросы)
python3 tests/test_source_card.py   # карточка IP, группировка, доверенность CIDR (whois мокается)
python3 tests/rdns_group_rule.py    # правило RDNS → домен группировки
```

## Эксплуатация

- **Бэкап**: `docker compose stop && cp data/dmarc.db <куда> && docker compose start`
- **Логи**: `docker logs -f dmarc-receiver`
- **«Забрать сейчас»**: кнопка в шапке — внеочередной опрос ящика
- **Обновление**: `git pull && docker compose up -d --build`
- **Рост базы**: ~1–3 МБ/мес при 30–40 письмах в сутки

## Структура

```
app/           конфиг, схема БД, парсер, poller, whois, enrich, alerts, web
app/templates/ Jinja2-шаблоны (дашборд, источники, отчёты, настройки, jobs)
app/static/    стили + локальный Chart.js (без CDN)
fixtures/      тестовые DMARC-отчёты (Яндекс/Microsoft/битые)
tests/         автотесты без реального ящика (в т.ч. эмулятор POP3-сервера)
docs/          архитектурная записка
```

## Лицензия

MIT — см. [LICENSE](LICENSE).
