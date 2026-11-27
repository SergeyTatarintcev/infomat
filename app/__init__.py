import logging
from flask import Flask
from config import Config


def configure_logging(app: Flask) -> None:
    """Настраивает базовое логирование приложения."""
    log_level_name = app.config.get("LOG_LEVEL", "INFO").upper()
    log_level = getattr(logging, log_level_name, logging.INFO)

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    app.logger.setLevel(log_level)


def create_app(config_class=Config) -> Flask:
    """Фабрика создания и инициализации экземпляра Flask-приложения."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    configure_logging(app)

    from app.routes import main_bp
    app.register_blueprint(main_bp)

    app.logger.info("Приложение «Инфомат» успешно инициализировано.")
    return app
