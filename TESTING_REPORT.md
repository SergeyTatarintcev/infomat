# Отчёт о тестировании — Инфомат

**Дата:** 2026-11-30
**Окружение:** Windows 11, Python 3.14.8, pytest 9.2.0
**Плагины:** pytest-playwright 0.10.0, requests-mock 1.12.1
**Точка запуска:** `py -m pytest` (без e2e), `py -m pytest -m e2e` (e2e)

## Контекст

На текущем этапе реальный API медицинской информационной системы (МИС)
ещё не согласован. В проекте используется `mock_api.py` — заглушка на Flask,
воспроизводящая контракт (`/doctors`, `/schedule`, `/appointments`,
`/appointments/search`, `DELETE /appointments/<id>`).

**Все интеграционные и e2e-тесты гоняются против mock_api.** При появлении
реального API потребуется повторный прогон и адаптация `api_client.py`.

## Итог прогона

| Категория | Собрано | Passed | Failed | Errors |
|---|---|---|---|---|
| unit | 26 | 25 | 1 | 0 |
| integration | 17 | 16 | 1 | 0 |
| routes | 21 | 21 | 0 | 0 |
| e2e | 4 | 0 | 0 | 4 |
| **ВСЕГО** | **76** | **69 (91%)** | **3** | **4** |

После `py -m pytest -m e2e`: 4 ошибки на setup (ScopeMismatch) — общие
с основным прогоном, детали ниже.

## Покрытие по 10 задачам тестирования

| № | Задача | Покрыто | Где |
|---|---|---|---|
| 1 | Получение доступного расписания | ✅ | `test_total_free_slots_is_27`, `test_schedule_ok`, `test_doctor_detail_ok` |
| 2 | Отсутствие свободных записей | ✅ | `test_no_free_slots_when_all_booked` |
| 3 | Успешное создание записи | ✅ | `test_booking_creates_active`, `test_create_appointment_ok` |
| 4 | Успешная отмена записи | ✅ | `test_cancel_succeeds_and_frees_slot`, `test_confirm_ok` |
| 5 | Некорректные входные данные | ✅ | 3 файла unit (~25 кейсов), `test_search_validation_error` |
| 6 | Недоступность внешнего API | ✅ | `test_connection_error_is_outcome_unknown`, `test_search_simulate_error` |
| 7 | Таймаут | ✅ | `test_timeout_is_outcome_unknown` |
| 8 | Повторное нажатие «Записаться» | ✅ (server) / ⏳ (UI) | `test_booking_idempotent_for_same_patient` (server), e2e — ждёт фикса scope |
| 9 | Автосброс на главный экран | ❌ | не покрыто; требуется правка `base.html` (см. ниже) |
| 10 | Отсутствие данных предыдущего пациента | ⚠️ | в коде нечего чистить (`<input>` без storage); после появления `sessionStorage` — добавить тест |

## Сбои и их классификация

### 🔴 e2e — ScopeMismatch (4 ошибки, единая причина)

```
ScopeMismatch: You tried to access the function scoped fixture live_app
with a session scoped request object.
```

**Причина:** переопределение `browser_context_args` (session-scope в
`pytest-playwright`) тянет `live_app` (function-scope). Ошибка в тестовой
обвязке, не в коде проекта.

**Фикс:** удалить кастомный `browser_context_args` из `tests/conftest.py`,
в e2e-тестах передавать `live_app` как аргумент и использовать абсолютный URL.

### 🟠 `test_double_booking_different_patient_returns_conflict` (400 ≠ 409)

**Причина:** после записи p1 слот уходит из расписания. При попытке p2
предварительная проверка `_verify_slot_matches_selection` (server-side)
видит отсутствие слота и возвращает **400** с `slot_conflict=True`.
**409** возможен только в race condition, когда слот ещё в расписании, но
API параллельно занял его.

**Фикс:** тест должен проверять `slot_conflict is True` и принимать оба
кода (400, 409). Код проекта менять не нужно — это осознанная защита.

### 🟠 `test_parse_patient_id_invalid[1.5]` — не бросил `ValidationError`

**Причина:** `parse_patient_id(1.5)` в текущей реализации вернёт `1`
(`int()` усекает float без исключения). Тест ошибочно предполагал raise.

**Рекомендация (вариант B, правильнее):** добавить в `cancel_service.parse_patient_id`
явную проверку типа:
```python
if isinstance(raw_value, bool) or not isinstance(raw_value, (int, str)):
    raise ValidationError("ID пациента должен быть целым числом.")
```
Это закрывает латентный баг и не ломает остальные тесты.

### 🟠 `test_invalid_input[raw_patient_id=0]` — **реальный баг в `appointment_service.py`**

```
AssertionError: assert 'положительным' in 'Введите идентификатор пациента'
```

**Причина:** в `validate_booking_input`:
```python
patient_str = str(raw_patient_id or "").strip()
```
`0` falsy → превращается в `""` → срабатывает ветка «Введите идентификатор»
вместо «должен быть положительным». `"0"` (строка) при этом проходит
правильно — классический баг `or`.

**Фикс (одна строка):**
```python
patient_str = str(raw_patient_id if raw_patient_id is not None else "").strip()
```

## Что осталось за пределами тестов

1. **Пункт 9 (автосброс сеанса).** В `base.html` таймер жёстко 60 секунд,
   тест длился бы минуту. Требуется вынести константу в `window.__IDLE_TIMEOUT_OVERRIDE`
   (правка фронта, ~2 строки). После этого e2e-тест возможен.
2. **Пункт 10 (утечка данных прошлого пациента).** В текущем коде данные
   пациента живут только в `<input>` и не сохраняются — формально нечему
   течь. Имеет смысл пересмотреть после появления `localStorage`/`sessionStorage`.

## Зависимость от реального API

Все 76 тестов используют `mock_api.py`. Тесты **проверяют бизнес-логику
сервисного слоя и контракт интерфейса**, но **не гарантируют совместимость
с реальной МИС**. При появлении спецификации:

- обновить `api_client.py` (схемы полей, коды ответов);
- пересмотреть `_verify_slot_matches_selection` — возможно, лишний round-trip;
- пересмотреть маппинг ошибок `_map_api_error` (409/404/400/401-403);
- повторно прогнать `py -m pytest` + e2e, ожидать расхождений.

## Команды для воспроизведения

```powershell
# unit + integration + routes
py -m pytest

# только e2e (требуется установленный Google Chrome или Microsoft Edge)
py -m pytest -m e2e

# e2e с визуальным наблюдением (для отладки)
py -m pytest -m e2e --headed --slowmo=300 -x

# сводный отчёт в HTML
py -m pytest --html=report.html --self-contained-html
```