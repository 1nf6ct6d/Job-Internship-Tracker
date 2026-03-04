# Job Internship Tracker (MVP)

MVP-пайплайн для поиска реальных стажировок в русских бигтехах с уведомлениями в Telegram и экспортом в CSV/Excel.

Текущие источники (JSON API HH):
- Ozon (`2180`)
- Яндекс (`1740`)
- СБЕР (`3529`)
- МТС (`3776`)

## Быстрый запуск

```powershell
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m jit.main
```

## Запуск по расписанию

Один лучший вариант для MVP: системный планировщик.
- Windows: Task Scheduler
- Linux/Mac: cron

### Windows скрипт

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_pipeline.ps1
```

### Linux/Mac скрипт

```bash
chmod +x ./scripts/run_pipeline.sh
./scripts/run_pipeline.sh
```

### Windows Task Scheduler (каждые 30 минут)

```powershell
schtasks /Create /TN "JobInternshipTracker" /SC MINUTE /MO 30 /TR "powershell -ExecutionPolicy Bypass -File \"C:\УЧЁБА\DE\PET PROJECTS\Job Internship Tracker\scripts\run_pipeline.ps1\"" /F
```

Проверка:

```powershell
schtasks /Run /TN "JobInternshipTracker"
schtasks /Query /TN "JobInternshipTracker" /V /FO LIST
```

Удаление:

```powershell
schtasks /Delete /TN "JobInternshipTracker" /F
```

### Linux/Mac cron (каждые 30 минут)

```bash
crontab -e
```

```cron
*/30 * * * * /bin/bash /absolute/path/to/project/scripts/run_pipeline.sh >> /absolute/path/to/project/logs/cron.log 2>&1
```

```bash
crontab -l
```

## Минимальные переменные в `.env`

```env
APP_ENV=dev
LOG_LEVEL=INFO
SQLITE_PATH=data/sqlite/jit.db
MAX_TELEGRAM_NOTIFICATIONS=5
EXPORTS_DIR=exports

INTERNSHIP_KEYWORDS=internship,intern,стажировка,стажер,trainee
ROLE_KEYWORDS=data engineer,инженер данных,data analyst,аналитик данных,data science,data scientist

TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...

HH_API_BASE_URL=https://api.hh.ru
HH_BIGTECH_EMPLOYERS=ozon:2180,yandex:1740,sber:3529,mts:3776
HH_PER_PAGE=100
HH_MAX_PAGES=2
HH_SEARCH_TEXT=internship OR intern OR стажер OR стажировка

HTTP_TIMEOUT_SEC=20
RETRY_ATTEMPTS=3
RETRY_INITIAL_DELAY_SEC=1.0
RETRY_BACKOFF_FACTOR=2.0
```

## Экспорт витрины (CSV/Excel)

После каждого запуска создаются файлы:
- `exports/vacancies_YYYYMMDD_HHMMSS.csv`
- `exports/vacancies_YYYYMMDD_HHMMSS.xlsx`

## Метрики в логе

- `fetch_errors`
- `parse_errors`
- `validation_errors`
- `new_inserts`
- `total_in_db`