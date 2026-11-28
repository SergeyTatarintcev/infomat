
import os
import logging
from logging.handlers import RotatingFileHandler

from flask import Flask, render_template, request
from dotenv import load_dotenv
from werkzeug.exceptions import HTTPException

# Клиент API
from api_client import APIClient, APIError


load_dotenv()


app = Flask(__name__)



os.makedirs("logs", exist_ok=True)

log_format = logging.Formatter(
    "%(asctime)s - %(levelname)s - %(message)s"
)

file_handler = RotatingFileHandler(
    "logs/app.log",
    maxBytes=1024 * 1024,
    backupCount=5,
    encoding="utf-8"
)

file_handler.setFormatter(log_format)
file_handler.setLevel(logging.INFO)

console_handler = logging.StreamHandler()
console_handler.setFormatter(log_format)
console_handler.setLevel(logging.INFO)

app.logger.handlers.clear()
app.logger.addHandler(file_handler)
app.logger.addHandler(console_handler)
app.logger.setLevel(logging.INFO)


try:
    api_client = APIClient()
    app.logger.info("APIClient успешно инициализирован")

except Exception:
    api_client = None
    app.logger.exception(
        "Не удалось инициализировать APIClient"
    )

@app.errorhandler(404)
def not_found_error(error):

    app.logger.warning(
        "404 ошибка: пользователь пытался открыть страницу %s",
        request.path
    )

    return render_template(
        "error.html",
        title="Страница не найдена",
        message=(
            "Такой страницы не существует. "
            "Вернитесь на главный экран."
        )
    ), 404


@app.errorhandler(500)
def internal_error(error):

    app.logger.error("Внутренняя ошибка сервера (500)")

    return render_template(
        "error.html",
        title="Ошибка сервера",
        message=(
            "Что-то пошло не так на нашей стороне. "
            "Мы уже работаем над этим."
        )
    ), 500


@app.errorhandler(Exception)
def handle_exception(error):
    if isinstance(error, HTTPException):
        return error
    app.logger.exception("Непредвиденная ошибка приложения")

    return render_template(
        "error.html",
        title="Упс!",
        message=(
            "Произошла непредвиденная ошибка. "
            "Попробуйте позже."
        )
    ), 500


# Главная страница
@app.route("/")
def index():

    return (
        "<h1>Главный экран (в разработке)</h1>"
        "<a href='/info'>Перейти в инфо-окно</a>"
    )


# Информационное окно
@app.route("/info")
def info_page():

    clinic_data = {
        "name": "Городская поликлиника №1",
        "phone": "+7 (999) 123-45-67",
        "address": "ул. Ленина, д. 10",
        "work_time": "Пн-Пт: 08:00 - 20:00"
    }

    app.logger.info(
        "Успешно отображено информационное окно"
    )

    return render_template(
        "info.html",
        clinic=clinic_data
    )


# Тестирование обработки ошибок API
@app.route("/test-error")
def test_error():

    app.logger.info(
        "Тестируем обработку ошибки API от APIClient"
    )

    if api_client is None:

        app.logger.error(
            "API-клиент недоступен: ошибка инициализации"
        )

        return render_template(
            "error.html",
            title="Ошибка конфигурации",
            message="Не удалось подключить клиент API."
        ), 500

    try:
        api_client._request(
            "GET",
            "/non_existent_endpoint"
        )

    except APIError as error:
        app.logger.error(
            "Перехвачена APIError (HTTP status: %s)",
            error.status_code
        )

        return render_template(
            "error.html",
            title="Ошибка API",
            message=(
                "Сервис временно недоступен. "
                "Попробуйте позже."
            )
        ), 503

    return "Тест завершён. Ошибок не обнаружено."



if __name__ == "__main__":

    app.run(
        debug=True,
        host="0.0.0.0",
        port=5000
    )
