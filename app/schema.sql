-- Схема DMARC Receiver (SQLite). Миграции не нужны: CREATE IF NOT EXISTS.
CREATE TABLE IF NOT EXISTS reports (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id     TEXT UNIQUE NOT NULL,      -- уникальный id от ресторана-отправителя (дедуп)
  org_name      TEXT,                      -- кто прислал (google.com, mail.ru ...)
  email         TEXT,
  date_begin    TEXT,                      -- ISO UTC начала окна
  date_end      TEXT,                      -- ISO UTC конца окна
  policy_domain TEXT,
  policy_p      TEXT, policy_sp TEXT, policy_pct INTEGER,
  policy_adkim  TEXT, policy_aspf TEXT,
  raw_file      TEXT,                      -- имя gz в RAW_DIR для drill-down
  fetched_at    TEXT
);

CREATE TABLE IF NOT EXISTS report_records (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id   INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  source_ip   TEXT,
  count       INTEGER DEFAULT 1,
  dkim_pass   INTEGER DEFAULT 0,           -- DKIM выровнен и прошёл (policy_evaluated)
  spf_pass    INTEGER DEFAULT 0,
  dkim_raw    TEXT,                        -- сырой результат подписи из auth_results
  spf_raw     TEXT,
  disposition TEXT DEFAULT 'none',
  header_from   TEXT, envelope_from TEXT,
  spf_domain  TEXT, dkim_domain TEXT, dkim_selector TEXT,
  evaluated   INTEGER DEFAULT 0            -- итог DMARC: pass = dkim_pass OR spf_pass
);
CREATE INDEX IF NOT EXISTS idx_rr_report ON report_records(report_id);
CREATE INDEX IF NOT EXISTS idx_rr_ip     ON report_records(source_ip);
CREATE INDEX IF NOT EXISTS idx_rr_hfrom  ON report_records(header_from);

-- Кеш обогащения IP (RDNS + GeoIP + org из whois), фоновый поток
CREATE TABLE IF NOT EXISTS ip_info (
  ip TEXT PRIMARY KEY, rdns TEXT, country TEXT, org_name TEXT, updated TEXT
);

-- Кеш whois по IP (TTL 30 дней, кнопка «Обновить» в карточке IP)
CREATE TABLE IF NOT EXISTS whois_cache (
  ip        TEXT PRIMARY KEY,
  org       TEXT,
  netname   TEXT,
  country   TEXT,
  abuse     TEXT,
  net_range TEXT,                       -- диапазон сети из inetnum/NetRange
  server    TEXT,
  raw       TEXT,
  updated   TEXT
);

-- Ручной список-исключение: доверенные IP / подсети / домены отправителей
CREATE TABLE IF NOT EXISTS trusted (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  kind     TEXT NOT NULL CHECK (kind IN ('ip','cidr','domain','rdns')),
  value    TEXT NOT NULL UNIQUE,
  cidr     TEXT,                         -- для kind='cidr': нормализованная подсеть
  note     TEXT,
  added_at TEXT
);

-- Настройки из веб-мордочки (перезаписывают bootstrap-значения .env)
CREATE TABLE IF NOT EXISTS settings (
  key   TEXT PRIMARY KEY,
  value TEXT
);

-- Плашка уведомлений в шапке
CREATE TABLE IF NOT EXISTS alerts (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  key        TEXT UNIQUE NOT NULL,         -- дедуп алертов
  type       TEXT,                         -- policy | newip | spike
  severity   TEXT DEFAULT 'info',          -- info | warning | critical
  title_ru   TEXT, title_en TEXT,
  text_ru    TEXT, text_en TEXT,
  created_at TEXT, is_read INTEGER DEFAULT 0
);

-- Состояние писем в ящике: дедуп + удаление через MAIL_DELETE_AFTER_H
CREATE TABLE IF NOT EXISTS mail_state (
  uidl       TEXT PRIMARY KEY,
  msg_id     TEXT,
  raw_file   TEXT,
  status     TEXT,                         -- parsed | skipped
  first_seen TEXT,
  deleted_at TEXT
);

-- История фоновых заданий (плашка-«листик»)
CREATE TABLE IF NOT EXISTS jobs_log (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  ts      TEXT,
  job     TEXT,                           -- poll | whois | enrich | cleanup | alert
  detail  TEXT,
  status  TEXT DEFAULT 'ok'               -- ok | warn | error
);
CREATE INDEX IF NOT EXISTS idx_jobs_ts ON jobs_log(ts DESC);
