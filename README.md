# Счётчик посещений
Автор: Харитонова Анастасия
Задача: реализовать сервер, который регистрирует посещения, считает обычных и уникальных посетителей, показывает статистику по времени и браузерам и формирует картинку-счётчик для сайта.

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
- `GET /badge.png` — возвращает PNG-картинку с количеством посещений и уникальных посетителей,
  пригодную для вставки на сайт.

Пример ответа `GET /stats`:

```json
{
  "visits": {
    "day": 2,
    "month": 5,
    "year": 5,
    "total": 7
  },
  "unique_visits": {
    "day": 2,
    "month": 4,
    "year": 4,
    "total": 6
  },
  "by_month": {
    "01": 1, "02": 1, "03": 1, "04": 1, "05": 1, "06": 1,
    "07": 1, "08": 0, "09": 0, "10": 0, "11": 0, "12": 0
  },
  "by_weekday": {
    "Mon": 1, "Tue": 1, "Wed": 1, "Thu": 1, "Fri": 1,
    "Sat": 1, "Sun": 1
  },
  "by_hour": {
    "00": 1, "01": 1, "02": 1, "03": 1, "04": 1, "05": 1,
    "06": 1, "07": 0, "08": 0, "09": 0, "10": 0, "11": 0,
    "12": 0, "13": 0, "14": 0, "15": 0, "16": 0, "17": 0,
    "18": 0, "19": 0, "20": 0, "21": 0, "22": 0, "23": 0
  },
  "by_browser": {
    "Chrome": 1,
    "Firefox": 1,
    "Safari": 1,
    "Edge": 1,
    "Opera": 1,
    "Yandex": 1,
    "Other": 1
  }
}
```

Уникальность определяется по cookie браузера: повторные запросы с той же cookie увеличивают число посещений, но не
число уникальных посетителей за соответствующий период. Если клиент не сохраняет cookie или удалит её, следующий запрос
будет считаться новым уникальным посетителем.

Встраивание картинки-счётчика:

```html
<img src="https://your-counter.example/badge.png" alt="Счётчик посещений">
```

Картинка показывает общее число посещений и уникальных посетителей этого сервера.

## Тесты

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -v
```

На macOS/Linux после активации виртуального окружения используйте
`python -m pip install -r requirements-dev.txt` и `python -m pytest -v`.
