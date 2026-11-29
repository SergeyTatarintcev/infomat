
# API — Инфомат

Пока реального API нет, сделал Mock API на Flask,
чтобы можно было разрабатывать и тестировать проект.

## Что сделано

- Получение врачей и расписания.
- Создание, поиск и отмена записей.
- Отдельный HTTP-клиент.
- Авторизация через Bearer Token.
- Настройки подключения через .env.
- Таймауты и проверка ответов.
- Обработка сетевых ошибок.

## Как запустить

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Заполняем .env:

```env
API_BASE_URL=http://127.0.0.1:5001
API_TOKEN=mock_test_token
API_CONNECT_TIMEOUT=3
API_READ_TIMEOUT=10
```

Запускаем сервер:

```bash
python mock_api.py
```

## Endpoint'ы

| Метод | Адрес | Назначение |
|---|---|---|
| GET | /doctors | Список врачей |
| GET | /schedule | Расписание |
| POST | /appointments | Создание записи |
| POST | /appointments/search | Поиск записей |
| DELETE | /appointments/{id} | Отмена записи |

## Как пользоваться

Для бэкенда есть готовый класс APIClient.

```python
from api_client import APIClient

api = APIClient()

doctors = api.get_doctors()
schedule = api.get_schedule(doctor_id=1)

appointment = api.create_appointment(1001, 1)
appointments = api.search_appointments(1001)
api.cancel_appointment(appointment["id"], 1001)
```

Адрес, токен и таймауты подтягиваются из .env.

Ошибки запросов передаются через APIError.
У исключения есть status_code и outcome_unknown.

Если outcome_unknown = True, сначала проверяем
состояние записи, а не повторяем операцию.

Логирование и отображение ошибок в интерфейсе
будут реализованы отдельно на этапе 8.

## Для тестировщика

Изначально есть 3 врача и 27 свободных слотов.
Можно использовать patient_id = 1001.

Тестовые маршруты (GET):

- /test/slow — таймаут.
- /test/bad-json — неправильный JSON.
- /test/bad-content — неправильный формат.
- /test/missing-field — отсутствующее поле.
- /test/wrong-type — неправильный тип данных.
- /test/server-error — ошибка 500.

Все запросы требуют Bearer Token.

## Важно

- После перезапуска сервера записи сбрасываются.
- .env не загружаем на GitHub.
- Настоящая идентификация пациентов не реализована.
- После получения документации реального API
  нужно будет адаптировать клиент.




## Подключение к основному приложению

APIClient подключён через app/services/schedule_service.py.
Форматы данных согласованы через адаптер.

В .env указываем SCHEDULE_SOURCE=api.

Запускаем в двух терминалах:

- python mock_api.py — API на порту 5001.
- python run.py — приложение на порту 5000.

Если указать SCHEDULE_SOURCE=mock,
будут использоваться старые локальные данные.

Получение расписания, отключение API
и восстановление соединения проверены.


## Передача slot_id и проверка записи

- Добавлено поле `slot_details_by_date`, содержащее время приёма и уникальный `slot_id`.
- Сохранён старый формат `slots_by_date` для совместимости.
- Интерфейс сохраняет идентификатор выбранного талона.
- Проверены создание, поиск и отмена записи через Mock API.
- Проверено освобождение талона после отмены записи.

Подключение записи и отмены к пользовательскому интерфейсу выполняется совместно с разработчиками этапов 4 и 5.