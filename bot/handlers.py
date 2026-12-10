"""Обработчики команд, сообщений и кнопок Telegram-бота."""

import logging
from html import escape

from telegram import Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from bot.formatters import format_articles
from bot.keyboards import MAIN_KEYBOARD, settings_keyboard
from models.user_settings import UserSettings
from repositories.settings_repository import SettingsRepository
from services.news_api_client import (
    NewsAPIClient,
    NewsAPIError,
    NewsAPIKeyError,
    NewsRateLimitError,
)
from utils.validators import validate_topic


logger = logging.getLogger(__name__)
INPUT_MODE_KEY = "input_mode"


def get_repository(context: ContextTypes.DEFAULT_TYPE) -> SettingsRepository:
    return context.application.bot_data["settings_repository"]


def get_news_client(context: ContextTypes.DEFAULT_TYPE) -> NewsAPIClient:
    return context.application.bot_data["news_client"]


def settings_description(settings: UserSettings) -> str:
    """Готовит текстовое описание текущих настроек."""

    return (
        "<b>Ваши настройки NewsRadar</b>\n\n"
        f"Тема по умолчанию: <b>{escape(settings.default_topic)}</b>\n"
        f"Период: <b>{settings.period_label()}</b>\n"
        f"Количество новостей: <b>{settings.max_results}</b>"
    )


async def start_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Приветствие и создание настроек нового пользователя."""

    user = update.effective_user
    message = update.effective_message
    if user is None or message is None:
        return

    get_repository(context).get_settings(user.id)
    context.user_data.pop(INPUT_MODE_KEY, None)
    await message.reply_text(
        "Привет! Я <b>NewsRadar</b> — бот для поиска актуальных новостей.\n\n"
        "Выберите действие в меню или просто отправьте мне тему, "
        "например: <i>искусственный интеллект</i>.\n\n"
        "Ваши настройки будут сохранены для следующих запусков.",
        parse_mode=ParseMode.HTML,
        reply_markup=MAIN_KEYBOARD,
    )


async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Показывает список команд и краткую инструкцию."""

    message = update.effective_message
    if message is None:
        return

    await message.reply_text(
        "<b>Как пользоваться NewsRadar</b>\n\n"
        "/news — новости по сохранённой теме.\n"
        "/search тема — поиск по указанной теме.\n"
        "/settings — тема по умолчанию, период и количество публикаций.\n"
        "/help — эта справка.\n\n"
        "Также можно нажать «Поиск по теме» или отправить тему обычным сообщением.\n\n"
        "Примечание: бесплатный Developer-план NewsAPI может предоставлять публикации "
        "с задержкой около 24 часов.",
        parse_mode=ParseMode.HTML,
        reply_markup=MAIN_KEYBOARD,
    )


async def news_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Ищет новости по теме, сохранённой в настройках пользователя."""

    user = update.effective_user
    message = update.effective_message
    if user is None or message is None:
        return

    settings = get_repository(context).get_settings(user.id)
    await send_news(message, settings.default_topic, settings, context)


async def search_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Обрабатывает /search и поиск с аргументом команды."""

    user = update.effective_user
    message = update.effective_message
    if user is None or message is None:
        return

    if context.args:
        await search_by_topic(message, " ".join(context.args), user.id, context)
        return

    context.user_data[INPUT_MODE_KEY] = "search"
    await message.reply_text(
        "Напишите тему, по которой нужно найти новости. Например: <i>космос</i>.",
        parse_mode=ParseMode.HTML,
        reply_markup=MAIN_KEYBOARD,
    )


async def settings_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Показывает текущие настройки и кнопки их изменения."""

    user = update.effective_user
    message = update.effective_message
    if user is None or message is None:
        return

    context.user_data.pop(INPUT_MODE_KEY, None)
    settings = get_repository(context).get_settings(user.id)
    await message.reply_text(
        settings_description(settings),
        parse_mode=ParseMode.HTML,
        reply_markup=settings_keyboard(settings),
    )


async def settings_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Сохраняет выбор пользователя из inline-меню настроек."""

    query = update.callback_query
    user = update.effective_user
    if query is None or user is None:
        return

    await query.answer()
    data = (query.data or "").split(":")
    if len(data) < 2 or data[0] != "settings":
        return

    repository = get_repository(context)

    if data[1] == "topic":
        context.user_data[INPUT_MODE_KEY] = "default_topic"
        if query.message is not None:
            await query.message.reply_text(
                "Отправьте новую тему по умолчанию. Например: <i>технологии</i>.",
                parse_mode=ParseMode.HTML,
                reply_markup=MAIN_KEYBOARD,
            )
        return

    if len(data) == 3 and data[1] == "period":
        if data[2] not in {"24h", "7d"}:
            return
        repository.update_setting(user.id, "timespan", data[2])
    elif len(data) == 3 and data[1] == "count":
        if data[2] not in {"5", "10"}:
            return
        repository.update_setting(user.id, "max_results", int(data[2]))
    else:
        return

    settings = repository.get_settings(user.id)
    if query.message is not None:
        await query.edit_message_text(
            settings_description(settings),
            parse_mode=ParseMode.HTML,
            reply_markup=settings_keyboard(settings),
        )


async def handle_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Обрабатывает кнопки главного меню и произвольный текстовый ввод."""

    user = update.effective_user
    message = update.effective_message
    if user is None or message is None or message.text is None:
        return

    text = message.text.strip()
    input_mode = context.user_data.get(INPUT_MODE_KEY)

    if input_mode == "default_topic":
        context.user_data.pop(INPUT_MODE_KEY, None)
        try:
            topic = validate_topic(text)
        except ValueError as error:
            await message.reply_text(str(error), reply_markup=MAIN_KEYBOARD)
            return

        get_repository(context).update_setting(user.id, "default_topic", topic)
        await message.reply_text(
            f"Тема по умолчанию изменена на: <b>{escape(topic)}</b>.",
            parse_mode=ParseMode.HTML,
            reply_markup=MAIN_KEYBOARD,
        )
        return

    if input_mode == "search":
        context.user_data.pop(INPUT_MODE_KEY, None)
        await search_by_topic(message, text, user.id, context)
        return

    if text == "Последние новости":
        settings = get_repository(context).get_settings(user.id)
        await send_news(message, settings.default_topic, settings, context)
    elif text == "Поиск по теме":
        context.user_data[INPUT_MODE_KEY] = "search"
        await message.reply_text(
            "Введите тему для поиска. Например: <i>искусственный интеллект</i>.",
            parse_mode=ParseMode.HTML,
            reply_markup=MAIN_KEYBOARD,
        )
    elif text == "Настройки":
        settings = get_repository(context).get_settings(user.id)
        await message.reply_text(
            settings_description(settings),
            parse_mode=ParseMode.HTML,
            reply_markup=settings_keyboard(settings),
        )
    elif text == "Помощь":
        await help_command(update, context)
    else:
        # Любое обычное сообщение трактуется как поисковый запрос.
        await search_by_topic(message, text, user.id, context)


async def search_by_topic(
    message,
    topic_text: str,
    user_id: int,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Проверяет пользовательскую тему и запускает поиск."""

    try:
        topic = validate_topic(topic_text)
    except ValueError as error:
        await message.reply_text(str(error), reply_markup=MAIN_KEYBOARD)
        return

    settings = get_repository(context).get_settings(user_id)
    await send_news(message, topic, settings, context)


async def show_search_error(message, status_message, text: str) -> None:
    """Показывает ошибку отдельным сообщением, не редактируя статус поиска."""

    try:
        await status_message.delete()
    except TelegramError as error:
        # Даже если статус не удалось удалить, пользователь всё равно получит ошибку.
        logger.debug("Не удалось удалить статус поиска: %s", error)

    await message.reply_text(text, reply_markup=MAIN_KEYBOARD)


async def send_news(
    message,
    topic: str,
    settings: UserSettings,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Получает публикации и отправляет их пользователю отдельными сообщениями."""

    status_message = await message.reply_text(
        f"Ищу новости по теме «{topic}»...",
        reply_markup=MAIN_KEYBOARD,
    )

    try:
        articles = await get_news_client(context).search_news(
            topic=topic,
            timespan=settings.timespan,
            max_results=settings.max_results,
        )
    except NewsAPIKeyError as error:
        logger.error("Проблема с ключом NewsAPI: %s", error)
        await show_search_error(
            message,
            status_message,
            "Не удалось авторизоваться в новостном API. Проверьте NEWS_API_KEY "
            "в файле .env.",
        )
        return
    except NewsRateLimitError:
        await show_search_error(
            message,
            status_message,
            "Новостной сервис ограничил частоту запросов. "
            "Подождите немного и повторите поиск.",
        )
        return
    except NewsAPIError as error:
        logger.warning("Не удалось получить новости: %s", error)
        await show_search_error(
            message,
            status_message,
            "Не получилось получить новости: новостной сервис временно "
            "недоступен. Попробуйте позже.",
        )
        return
    except Exception:
        logger.exception("Непредвиденная ошибка при поиске новостей")
        await show_search_error(
            message,
            status_message,
            "Произошла непредвиденная ошибка при поиске. Попробуйте ещё раз.",
        )
        return

    messages = format_articles(topic, articles)
    try:
        await status_message.delete()
    except TelegramError as error:
        logger.debug("Не удалось удалить статус поиска: %s", error)
    for text in messages:
        await message.reply_text(
            text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
            reply_markup=MAIN_KEYBOARD,
        )


def register_handlers(application: Application) -> None:
    """Регистрирует все команды, callback-кнопки и текстовые сообщения."""

    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("news", news_command))
    application.add_handler(CommandHandler("search", search_command))
    application.add_handler(CommandHandler("settings", settings_command))
    application.add_handler(
        CallbackQueryHandler(settings_callback, pattern=r"^settings:")
    )
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text)
    )
