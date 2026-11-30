# Счётчик посещений
Автор: Харитонова Анастасия
Задача: реализовать web-сервер с ручкой счётчика посещений  и API получения статистик.

## Установка и запуск

Нужен Python 3.11 или новее. Команды выполняйте из папки `visit-counter`.

**Windows (PowerShell)**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

**macOS и Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

Swagger UI доступен по адресу <http://127.0.0.1:8000/docs>.

## API

- `POST /visit` — записывает одно посещение, устанавливает анонимную cookie
  `visitor_id` и возвращает актуальную статистику.
- `GET /stats` — возвращает статистику без регистрации нового посещения.

Пример ответа:

```json
{
  "visits": {
    "day": 12,
    "month": 154,
    "year": 2301,
    "total": 2301
  },
  "unique_visits": {
    "day": 8,
    "month": 91,
    "year": 714,
    "total": 714
  }
}
```

Уникальность определяется по cookie браузера: повторные запросы с той же cookie увеличивают число посещений, но не
число уникальных посетителей за соответствующий период. Если клиент не сохраняет cookie или удалит её, следующий запрос
будет считаться новым уникальным посетителем.

## Тесты

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -v
```

На macOS/Linux после активации виртуального окружения используйте
`python -m pip install -r requirements-dev.txt` и `python -m pytest -v`.
