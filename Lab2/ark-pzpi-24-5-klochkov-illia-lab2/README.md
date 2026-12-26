# Моніторинг якості повітря: сервер

REST API на FastAPI та PostgreSQL. Потрібен лише Docker із Compose.

## Запуск

Один раз створіть `.env` і замініть у ньому всі значення `replace-me`:

```sh
cp .env.example .env
```

Далі однією командою (міграції застосовуються під час старту):

```sh
docker compose up -d --build
```

- API: <http://127.0.0.1:18000/api/v1>
- Документація OpenAPI: <http://127.0.0.1:18000/docs>, схема: <http://127.0.0.1:18000/openapi.json>

Порт бази даних назовні не публікується. Якщо ваш UID відрізняється від 1000, запускайте
з `UID=$(id -u) GID=$(id -g)`.

## Демонстраційні дані

```sh
docker compose run --rm api python -m scripts.seed
```

Створює користувачів `admin@airq.example.com`, `operator@airq.example.com`,
`viewer@airq.example.com` (паролі `SEED_*_PASSWORD`), три приміщення, три вузли
(ключі `SEED_NODE_KEY_1..3`), вимірювання за добу та записи журналу.

## Міграції

```sh
docker compose run --rm api alembic upgrade head
docker compose run --rm api alembic downgrade base
docker compose run --rm api alembic check
docker compose run --rm api alembic revision --autogenerate -m "опис зміни"
```

`downgrade base` видаляє всі дані.

## Тести та перевірка коду

Тести працюють з окремою базою `<DB_NAME>_test`, яку самі створюють міграціями.

```sh
docker compose run --rm api pytest -q
docker compose run --rm api ruff check .
docker compose run --rm api ruff format --check .
```

Після зміни `requirements.txt` перезберіть образ: `docker compose build api`.

## Приклади запитів

```sh
set -a; . ./.env; set +a
API=http://127.0.0.1:18000/api/v1

# Вхід: у відповіді access_token.
curl -s $API/auth/login -H 'Content-Type: application/json' \
  -d "{\"email\":\"admin@airq.example.com\",\"password\":\"$SEED_ADMIN_PASSWORD\"}"

TOKEN=вставте-access_token
curl -s $API/rooms -H "Authorization: Bearer $TOKEN"
curl -s $API/rooms/1/latest -H "Authorization: Bearer $TOKEN"
curl -s "$API/rooms/1/measurements?metric=co2&limit=5" -H "Authorization: Bearer $TOKEN"

# Пакет від вузла. Повторний запуск поверне duplicates замість accepted.
curl -s $API/ingest/measurements -H "X-Node-Key: $SEED_NODE_KEY_1" \
  -H 'Content-Type: application/json' \
  -d '{"firmware":"1.0.0","records":[{"at":"2026-12-23T10:42:30Z","co2_ppm":1180,"temp_c":23.1}]}'

# Кнопка вузла: початок провітрювання; завершення надсилають із тим самим started_at.
curl -s $API/ingest/journal -H "X-Node-Key: $SEED_NODE_KEY_1" \
  -H 'Content-Type: application/json' \
  -d '{"kind":"ventilation","started_at":"2026-12-23T10:45:00Z"}'
```

## Будова

Запит проходить шлях router → service → repository → model. Роутери відповідають за HTTP і права,
сервіси за правила та транзакції, репозиторії за запити до бази. Помилки предметної області
визначені в `app/core/errors.py`, а коди HTTP їм призначає `app/main.py`.

Формат помилки: `{"error": {"code": "room_not_found", "message": "…"}}`.
