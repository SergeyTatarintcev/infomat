
import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask, render_template, request
from werkzeug.exceptions import HTTPException

from config import Config


def configure_logging(app: Flask) -> None:
    """Настраивает запись логов в файл и консоль."""

    log_level_name = app.config.get("LOG_LEVEL", "INFO").upper()
    log_level = getattr(logging, log_level_name, logging.INFO)

    # Папка logs будет находиться в корне проекта
    project_dir = os.path.dirname(app.root_path)
    logs_dir = os.path.join(project_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)

    log_format = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(message)s"
    )

    # Запись в файл с ротацией
    file_handler = RotatingFileHandler(
        os.path.join(logs_dir, "app.log"),
        maxBytes=1024 * 1024,
        backupCount=5,
        encoding="utf-8"
    )
    file_handler.setFormatter(log_format)
    file_handler.setLevel(log_level)

    # Вывод логов в консоль
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_format)
    console_handler.setLevel(log_level)

    # Убираем прежние обработчики, чтобы не дублировать записи
    app.logger.handlers.clear()

    app.logger.addHandler(file_handler)
    app.logger.addHandler(console_handler)
    app.logger.setLevel(log_level)
    app.logger.propagate = False


def register_error_handlers(app: Flask) -> None:
    """Регистрирует обработчики ошибок приложения."""

    @app.errorhandler(404)
    def not_found_error(error):
        app.logger.warning(
            "404 ошибка: пользователь открыл несуществующую страницу %s",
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
        app.logger.error(
            "Внутренняя ошибка сервера (500): %s",
            error
        )

        return render_template(
            "error.html",
            title="Ошибка сервера",
            message=(
                "Что-то пошло не так на нашей стороне. "
                "Попробуйте позже."
            )
        ), 500

    @app.errorhandler(Exception)
    def handle_exception(error):
        # Не превращаем стандартные HTTP-ошибки в 500
        if isinstance(error, HTTPException):
            return error

        app.logger.exception(
            "Непредвиденная ошибка приложения"
        )

        return render_template(
            "error.html",
            title="Упс!",
            message=(
                "Произошла непредвиденная ошибка. "
                "Попробуйте позже."
            )
        ), 500


def create_app(config_class=Config) -> Flask:
    """Создаёт и настраивает Flask-приложение."""

    app = Flask(__name__)
    app.config.from_object(config_class)

    # Настройка логирования
    configure_logging(app)

    # Регистрация обработчиков ошибок
    register_error_handlers(app)

    # Регистрация маршрутов
    from app.routes import main_bp
    app.register_blueprint(main_bp)

    app.logger.info(
        "Приложение «Инфомат» успешно инициализировано."
    )

    return app
