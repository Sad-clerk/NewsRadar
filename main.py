"""Точка входа в Telegram-бот NewsRadar."""

import logging

from telegram import Update
from telegram.ext import Application, ContextTypes

from bot.handlers import register_handlers
from config import load_config
from repositories.settings_repository import SettingsRepository
from services.news_api_client import NewsAPIClient


logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
# HTTPX logs full request URLs at INFO level. Telegram URLs contain the bot token,
# so keep these verbose request logs disabled to avoid leaking credentials.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


async def shutdown(application: Application) -> None:
    """Закрывает сетевые соединения при корректной остановке приложения."""

    news_client: NewsAPIClient | None = application.bot_data.get("news_client")
    if news_client is not None:
        await news_client.close()


async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Логирует необработанные ошибки и сообщает пользователю о проблеме."""

    error = context.error
    logger.error(
        "Необработанная ошибка при обработке обновления",
        exc_info=(type(error), error, error.__traceback__) if error else None,
    )

    if isinstance(update, Update) and update.effective_message is not None:
        try:
            await update.effective_message.reply_text(
                "Произошла внутренняя ошибка. Попробуйте выполнить действие ещё раз."
            )
        except Exception:
            logger.exception("Не удалось отправить сообщение об ошибке")


def main() -> None:
    """Загружает конфигурацию, подключает хранилище и запускает polling."""

    config = load_config()
    repository = SettingsRepository(config.database_path)
    news_client = NewsAPIClient(config.news_api_key, config.news_api_url)

    application = (
        Application.builder()
        .token(config.telegram_token)
        .post_shutdown(shutdown)
        .build()
    )
    application.bot_data["settings_repository"] = repository
    application.bot_data["news_client"] = news_client

    register_handlers(application)
    application.add_error_handler(error_handler)

    logger.info("NewsRadar запущен и ожидает сообщения Telegram.")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
